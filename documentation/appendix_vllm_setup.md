# Qwen 3.6 27B on UNISA HPC with vLLM

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/appendice_vllm_setup.md)

This guide describes the working configuration to serve `Qwen/Qwen3.6-27B` on an A100 of
the UNISA HPC cluster using vLLM, with an OpenAI-compatible endpoint reachable from MASS.

> ⚠️ **Note.** The commands below contain personal, environment-specific details of the
> UNISA HPC account (SSH login, home paths, SLURM account). Adapt them to your own
> account.

Result achieved:

- model: `Qwen/Qwen3.6-27B`
- backend: vLLM `0.20.1`
- PyTorch: `2.11.0+cu129`
- GPU: NVIDIA A100-SXM4 80GB
- dtype: `bfloat16`
- remote port: `8003`
- local Mac endpoint: `http://localhost:8003/v1`
- MASS config: `configs/models_local_qwen36_27b_hpc_vllm.yaml`
- tested server context: `32768` tokens
- MASS JSON mode: enabled with `supports_json: true`

## Setup

This section is for when you need to redo everything from scratch.

### 1. Connect to the cluster

Enable the FortiClient VPN.

From the Mac:

```bash
ssh -l g.dambrosio65@studenti.unisa.it lnode.hpc.unisa.it
```

Check that you are on a login node:

```bash
hostname
```

Expected output: `lnode01`, `lnode02`, or similar.

### 2. Create user folders

```bash
cd ~
mkdir -p ~/tools ~/venvs ~/hf_cache ~/src
```

### 3. Prepare the virtualenv

The system Python may not have `venv/ensurepip`. If you already have a working
environment, for example `sglang-qwen36`, use it to create a new virtualenv without
touching SGLang:

```bash
source ~/venvs/sglang-qwen36/bin/activate
python -m pip install -U virtualenv
python -m virtualenv ~/venvs/vllm-qwen36-cu129
deactivate
```

If instead you really start from scratch and do not yet have `virtualenv`:

```bash
python3 -m pip install --target ~/tools/virtualenv virtualenv
PYTHONPATH=~/tools/virtualenv python3 -m virtualenv ~/venvs/vllm-qwen36-cu129
```

Activate the new environment:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate
python -m pip install -U pip uv
```

### 4. Install CUDA PyTorch and vLLM

Install PyTorch CUDA 12.9:

```bash
uv pip install torch torchvision torchaudio \
  --index-url https://download.pytorch.org/whl/cu129
```

Install the exact vLLM CUDA 12.9 wheel:

```bash
uv pip install \
  "https://github.com/vllm-project/vllm/releases/download/v0.20.1/vllm-0.20.1+cu129-cp38-abi3-manylinux_2_31_x86_64.whl"
```

Update Transformers:

```bash
uv pip install -U git+https://github.com/huggingface/transformers.git
```

Verify on the login node:

```bash
python - <<'PY'
import torch, transformers, vllm
print("torch:", torch.__version__)
print("cuda:", torch.version.cuda)
print("cuda_available:", torch.cuda.is_available())
print("transformers:", transformers.__version__)
print("vllm:", vllm.__version__)
PY
```

Good output on the login node:

```text
torch: 2.11.0+cu129
cuda: 12.9
cuda_available: False
vllm: 0.20.1
```

`cuda_available: False` on the login node is normal. The important thing is that it is not
ROCm and that `torch.version.cuda` is `12.9`.

### 5. Download Qwen 3.6 27B

If you already downloaded it for SGLang/Transformers, skip this step.

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate
python -m pip install -U "huggingface_hub[cli]"

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

hf download Qwen/Qwen3.6-27B \
  --local-dir ~/hf_cache/models--Qwen--Qwen3.6-27B-local \
  --max-workers 4
```

Final local path:

```text
/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local
```

### 6. Request an A100 GPU

```bash
srun \
  --partition=gpuq \
  -A did_tesi_nlp_330 \
  --ntasks=1 \
  --cpus-per-task=8 \
  --gpus-per-task=1 \
  --time=06:00:00 \
  --pty bash
```

When it starts, the prompt becomes `gnode...`.

Check:

```bash
hostname
nvidia-smi
```

### 7. Verify vLLM on the GPU node

On the GPU node:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

python - <<'PY'
import torch, vllm
print("cuda_available:", torch.cuda.is_available())
print("gpu:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else None)
print("torch cuda:", torch.version.cuda)
print("vllm:", vllm.__version__)
PY
```

Good output:

```text
cuda_available: True
gpu: NVIDIA A100-SXM4-80GB
torch cuda: 12.9
vllm: 0.20.1
```

### 8. Start vLLM

> **Tool-calling (function calling).** The `--enable-auto-tool-choice` and
> `--tool-call-parser qwen3_coder` flags enable OpenAI-style function calling, required
> for the agents that use tools. Qwen 3.6 emits the calls in XML format
> (`<tool_call><function=name><parameter=x>val</parameter></function></tool_call>`): the
> correct parser is **`qwen3_coder`**. Do NOT use `hermes`: it does not hook this format
> and the API returns `tool_calls: []` (silent failure). Validated end-to-end on
> 2026-06-10. If you do not need tool-calling you can omit those two flags.

On the GPU node:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

vllm serve ~/hf_cache/models--Qwen--Qwen3.6-27B-local \
  --host 0.0.0.0 \
  --port 8003 \
  --dtype bfloat16 \
  --max-model-len 32768 \
  --gpu-memory-utilization 0.90 \
  --reasoning-parser qwen3 \
  --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder \
  --language-model-only
```

Good output:

```text
Resolved architecture: Qwen3_5ForConditionalGeneration
Using max model len 32768
Model loading took 50.22 GiB memory
GPU KV cache size: 262,872 tokens
Maximum concurrency for 32,768 tokens per request: 8.02x
Starting vLLM server on http://0.0.0.0:8003
Application startup complete.
```

Note: on the first start vLLM compiles and captures CUDA graphs. In our test the
initialization took a few minutes, but subsequent starts can reuse the cache in
`~/.cache/vllm`.

### 9. Open the SSH tunnel from the Mac

If the GPU node is, for example, `gnode02`, from the Mac:

```bash
ssh -L 8003:gnode02:8003 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

Leave this terminal open.

### 10. Test from the Mac

List models:

```bash
curl http://localhost:8003/v1/models
```

Chat:

```bash
curl http://localhost:8003/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local",
    "messages": [{"role": "user", "content": "Write exactly: Qwen up and running now"}],
    "max_tokens": 80,
    "temperature": 0.6,
    "top_p": 0.95
  }'
```

Expected response:

```text
Qwen up and running now
```

### 11. MASS configuration

In the MASS project the following was created:

```text
configs/models_local_qwen36_27b_hpc_vllm.yaml
```

The config uses:

```yaml
base_url: http://localhost:8003/v1
model: /home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local
api_key_env: LOCAL_QWEN_API_KEY
supports_json: true
```

The MASS project's `.env` file must contain:

```bash
LOCAL_QWEN_API_KEY=dummy
```

## Usage

This section is for when the setup is already done and you just need to restart the
server after a new SSH connection or after a SLURM job ends.

### 1. Connect to the login node

From the Mac, with the VPN active:

```bash
ssh -l g.dambrosio65@studenti.unisa.it lnode.hpc.unisa.it
```

### 2. Check for any active jobs

```bash
squeue -u "$USER"
```

If there is an old job to stop:

```bash
scancel JOBID
```

### 3. Request a GPU

```bash
srun \
  --partition=gpuq \
  -A did_tesi_nlp_330 \
  --ntasks=1 \
  --cpus-per-task=8 \
  --gpus-per-task=1 \
  --time=06:00:00 \
  --pty bash
```

When it starts, note the node:

```bash
hostname
```

Example:

```text
gnode02
```

### 4. Start the vLLM server on the GPU node

On the GPU node:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

vllm serve ~/hf_cache/models--Qwen--Qwen3.6-27B-local \
  --host 0.0.0.0 \
  --port 8003 \
  --dtype bfloat16 \
  --max-model-len 262144 \
  --gpu-memory-utilization 0.90 \
  --reasoning-parser qwen3 \
  --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder \
  --language-model-only
```

Leave this terminal open.

### 5. Open the tunnel from the Mac

In a new Mac terminal, replacing `gnode02` with the real node:

```bash
ssh -L 8003:gnode12:8003 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

Leave this terminal open too.

### 6. Quick test

From the Mac:

```bash
curl http://localhost:8003/v1/models
```

Then:

```bash
curl http://localhost:8003/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local",
    "messages": [{"role": "user", "content": "Write exactly: Qwen up and running now"}],
    "max_tokens": 80,
    "temperature": 0.6,
    "top_p": 0.95
  }'
```

If it responds, you can use MASS.

### 7. Start MASS with the vLLM config

In the MASS project select:

```text
configs/models_local_qwen36_27b_hpc_vllm.yaml
```

Or from the CLI:

```bash
python -m app.main \
  --models-config configs/models_local_qwen36_27b_hpc_vllm.yaml \
  --task "Build a CLI TODO app with tests"
```

### 8. Start a ProjectEval benchmark

Example:

```bash
python -m app.benchmark.projecteval_runner \
  --models-config configs/models_local_qwen36_27b_hpc_vllm.yaml \
  --system-config configs/system.yaml \
  --projecteval-root external/ProjectEval \
  --archive-root benchmark_archives/projecteval \
  --level 2 \
  --mode direct \
  --project-ids 1
```

If you use the MASS Streamlit UI, select the vLLM config in the models config field.

### 9. Manual batch mode without an open vLLM terminal

If you want the server to stay active for the 6 hours of the job even after closing SSH,
the Mac, or the terminal, use `sbatch` instead of `srun --pty bash`.

With `srun --pty bash`, the process stays tied to the interactive terminal. With
`sbatch`, instead, Slurm takes over the job: when the GPU node is assigned, it starts
`vllm serve` on its own and keeps it active until the end of the requested time or until
`scancel`.

Step-by-step procedure, starting from the login node prompt:

```text
g.dambrosio65@studenti.unisa.it@lnode02:~$
```

#### 9.1. Create the logs folder

```bash
mkdir -p ~/mass_vllm_logs
```

#### 9.2. Create the Slurm script

```bash
cat > ~/run_vllm_qwen36.sbatch <<'EOF'
#!/usr/bin/env bash
#SBATCH --job-name=mass-vllm-qwen36
#SBATCH --partition=gpuq
#SBATCH -A did_tesi_nlp_330
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus-per-task=1
#SBATCH --time=06:00:00
#SBATCH --output=/home/G.DAMBROSIO65/mass_vllm_logs/vllm-%j.out
#SBATCH --error=/home/G.DAMBROSIO65/mass_vllm_logs/vllm-%j.err

set -euo pipefail

hostname | tee ~/mass_vllm_node.txt

source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

vllm serve ~/hf_cache/models--Qwen--Qwen3.6-27B-local \
  --host 0.0.0.0 \
  --port 8003 \
  --dtype bfloat16 \
  --max-model-len 262144 \
  --gpu-memory-utilization 0.90 \
  --reasoning-parser qwen3 \
  --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder \
  --language-model-only
EOF
```

Check that the script exists:

```bash
ls -l ~/run_vllm_qwen36.sbatch
```

#### 9.3. Submit the job

```bash
sbatch ~/run_vllm_qwen36.sbatch
```

Expected output:

```text
Submitted batch job 123456
```

Note the job number. In the examples below we use `123456`, but you must replace it with
your real `JOBID`.

From this moment you can close the SSH terminal: the job stays queued or running on the
computing center.

#### 9.4. Check whether the job has started

```bash
squeue -j 123456
```

If in the `ST` column you see `PD`, the job is still queued. If you see `R`, the job is
running.

Good example:

```text
             JOBID PARTITION     NAME     USER ST       TIME  NODES NODELIST(REASON)
            486737      gpuq mass-vll g.dambro  R       0:27      1 gnode04
```

In this example the GPU node is `gnode04`.

#### 9.5. Read the assigned GPU node

When the job starts, the script saves the node in:

```bash
cat ~/mass_vllm_node.txt
```

Expected output:

```text
gnode04
```

You can also read it directly from Slurm:

```bash
squeue -j 123456 -o "%.18i %.2t %.10M %.20N %R"
```

#### 9.6. Follow the log until vLLM is ready

```bash
tail -f ~/mass_vllm_logs/vllm-486737.out
tail -n 120 ~/mass_vllm_logs/vllm-486737.err
```

Wait until a line similar to this appears in the log:

```text
Application startup complete.
```

At that point the vLLM server is ready. You can exit `tail` with `Ctrl+C`.

#### 9.7. Open the tunnel from the Mac

This command must be run in a Mac terminal, not inside SSH.

With the VPN active, replace `gnodeXX` with the real node read earlier:

```bash
ssh -L 8003:gnode04:8003 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

Example, if Slurm assigned `gnode04`:

```bash
ssh -L 8003:gnode09:8003 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

Leave the tunnel terminal open while you use MASS.

#### 9.8. Test from the Mac

In another Mac terminal:

```bash
curl http://localhost:8003/v1/models
```

If it responds, MASS can use:

```text
http://localhost:8003/v1
```

The tunnel is only needed when you want to use MASS from the Mac. If you shut down the Mac
or close the tunnel, the batch job and the vLLM server on the computing center stay
active. When you turn the Mac back on, reopen the VPN and the tunnel to the same node, if
the job is still within the 6 hours.

#### 9.9. Stop the server before the 6 hours

From the login node, replacing `123456` with your `JOBID`:

```bash
scancel 123456
```

### 10. What must stay open

For MASS to work you need:

1. The FortiClient VPN active.
2. A SLURM job active on `gpuq`.
3. The `vllm serve` server active:
   - in interactive mode, the vLLM terminal must stay open;
   - in manual batch mode with `sbatch`, the vLLM terminal is not needed because the
     process lives inside the Slurm job.
4. The SSH tunnel open on the Mac.
5. MASS open on the Mac.

### 11. How to stop everything

1. Stop the benchmark/MASS.
2. In the tunnel terminal press `Ctrl+C` or `exit`.
3. In the vLLM terminal press `Ctrl+C`.
4. Exit the GPU job:

   ```bash
   exit
   ```

5. Check:

   ```bash
   squeue -u "$USER"
   ```

6. If needed:

   ```bash
   scancel JOBID
   ```

### 12. Notes for wide-context tests

The config `models_local_qwen36_27b_hpc_vllm.yaml` is consistent with the server started
at `--max-model-len 32768`.

If you want to try wider contexts, restart vLLM increasing:

```bash
--max-model-len 65536
```

or:

```bash
--max-model-len 131072
```

Then a separate MASS config must be created with consistent `max_context` and
`max_tokens`. Do not use a wide config if the server was started with
`--max-model-len 32768`.

## 13. `aiq` partition variant (H100/SM90 GPU) + 262144 context

The `gpuq` partition assigns A100-80GB (SM80). The `aiq` partition instead assigns **H100
(SM90)** GPUs, and this changes three things compared to the standard setup. Validated on
2026-06-20: the `Qwen3.6-27B` model is **hybrid (Mamba layers)** and its native context is
**262144** (`max_position_embeddings: 262144`, `rope_type: default` → no YaRN up to 262k).

Three adjustments needed on `aiq`/H100:

1. **`--max-num-seqs 256`** — at 262144 context the VRAM leaves few "Mamba cache blocks"
   (each serves one sequence in decode). The default `max_num_seqs=1024` exceeds the
   available blocks and CUDA graph capture fails with
   `ValueError: max_num_seqs (1024) exceeds available Mamba cache blocks`. Lowering it to
   256 (concurrency is minimal for MASS) fixes it.
2. **`export VLLM_USE_DEEP_GEMM=0`** — on H100 vLLM attempts the FP8 DeepGEMM kernels, which
   are not installed, and dies with `RuntimeError: DeepGEMM backend is not available`. The
   model is in bf16, DeepGEMM is not needed: disable it. (The `Could not find nvcc` warning
   on the flashinfer GDN SM90 kernel is instead harmless: it falls back.)
3. **`#SBATCH --partition=aiq`** instead of `gpuq`. Check first with `sinfo -p aiq` and that
   the `did_tesi_nlp_330` account is allowed.

Ready `sbatch` script (rewrites `~/run_vllm_qwen36.sbatch`):

```bash
cat > ~/run_vllm_qwen36.sbatch <<'EOF'
#!/usr/bin/env bash
#SBATCH --job-name=mass-vllm-qwen36
#SBATCH --partition=aiq
#SBATCH -A did_tesi_nlp_330
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus-per-task=1
#SBATCH --time=06:00:00
#SBATCH --output=/home/G.DAMBROSIO65/mass_vllm_logs/vllm-%j.out
#SBATCH --error=/home/G.DAMBROSIO65/mass_vllm_logs/vllm-%j.err

set -euo pipefail

hostname | tee ~/mass_vllm_node.txt

source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub
export VLLM_USE_DEEP_GEMM=0

vllm serve ~/hf_cache/models--Qwen--Qwen3.6-27B-local \
  --host 0.0.0.0 \
  --port 8003 \
  --dtype bfloat16 \
  --max-model-len 262144 \
  --max-num-seqs 256 \
  --gpu-memory-utilization 0.95 \
  --reasoning-parser qwen3 \
  --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder \
  --language-model-only
EOF

sbatch ~/run_vllm_qwen36.sbatch
```

Successful startup log: `GPU KV cache size: ~345k tokens`, `Maximum concurrency for
262,144 tokens per request: ~1.3x`, then `Application startup complete.`.

### MASS config for the 262144 context

`max_context` in the MASS config does NOT limit the input: it is only used as a cap on the
**output** (clamp of the requested `max_tokens` and cap of the escalation in case of a
truncated response). The real 262144 window is provided by the server via
`--max-model-len`. Since the per-role `max_tokens` (≤ 65536) are already below 131072,
raising `max_context` to 262144 is mostly a matter of consistency/correctness (and is
needed if you want very long outputs). Keeping `max_context` lower than the server is safe;
keeping it higher than the server is risky (the escalation may request beyond the server's
limit). So, if you sometimes start the server at 131072/32768, do NOT use a 262144 config:
better a separate wide config.
```
