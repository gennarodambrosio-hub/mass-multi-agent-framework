# Qwen2.5-Coder 32B on UNISA HPC with vLLM

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/qwen25_coder_32b_hpc_vllm_setup.md)

This guide describes how to serve `Qwen/Qwen2.5-Coder-32B-Instruct` on the UNISA HPC
cluster with vLLM, exposing an OpenAI-compatible endpoint to use in MASS for the
multi-agent experiments.

> ⚠️ **Note.** The commands below contain personal, environment-specific details of the
> UNISA HPC account (SSH login, home paths, SLURM account). Adapt them to your own account.

The guide covers two modes:

1. **Standard 32k**: uses the model's original `config.json`, context `32768`, simpler and
   recommended for the first test.
2. **Wide 128k with YaRN**: uses a separate copy of the model with YaRN `rope_scaling`,
   context `131072`, recommended when the multi-agent system needs to pass a lot of code,
   logs, artifacts, and feedback.

Recommended initial setup:

- model: `Qwen/Qwen2.5-Coder-32B-Instruct`
- backend: vLLM, using the environment already created for Qwen3.6 if available
- GPU: 2 × NVIDIA A100 80GB
- parallelism: `--tensor-parallel-size 2`
- dtype: `bfloat16`
- remote port: `8004`
- local Mac endpoint: `http://localhost:8004/v1`
- local API key: dummy, via `.env`

## Notes on context and YaRN

The Qwen2.5-Coder 32B model card declares long-context up to `131072` tokens, but the
downloaded `config.json` is set by default to `32768` tokens.

To go beyond 32k, Qwen recommends YaRN, i.e. a `rope_scaling` configuration that extends
the model's positional encoding. In practice:

- without YaRN: use `--max-model-len 32768`;
- with YaRN `factor: 4.0`: you can use `--max-model-len 131072`.

Important: with vLLM YaRN is static. This means it stays active even for short prompts and
can slightly worsen quality or performance on short inputs. For this reason it is best to
keep two copies:

- standard 32k copy;
- wide 128k copy with YaRN.

## Setup from scratch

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

### 2. Prepare the folders

```bash
cd ~
mkdir -p ~/tools ~/venvs ~/hf_cache ~/src ~/mass_vllm_logs
```

### 3. Activate or create the vLLM environment

If the environment used for Qwen3.6 already exists:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate
```

Verify:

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

On the login node `cuda_available: False` is normal. The important thing is that the stack
is CUDA, not ROCm.

If the environment does not exist, create it as in the Qwen3.6 vLLM guide:

```bash
python3 -m pip install --target ~/tools/virtualenv virtualenv
PYTHONPATH=~/tools/virtualenv python3 -m virtualenv ~/venvs/vllm-qwen36-cu129
source ~/venvs/vllm-qwen36-cu129/bin/activate
python -m pip install -U pip uv

uv pip install torch torchvision torchaudio \
  --index-url https://download.pytorch.org/whl/cu129

uv pip install \
  "https://github.com/vllm-project/vllm/releases/download/v0.20.1/vllm-0.20.1+cu129-cp38-abi3-manylinux_2_31_x86_64.whl"

uv pip install -U git+https://github.com/huggingface/transformers.git
```

### 4. Download the standard 32k model

Do it from the login node, without occupying a GPU:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate
python -m pip install -U "huggingface_hub[cli]"

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

hf download Qwen/Qwen2.5-Coder-32B-Instruct \
  --local-dir ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local \
  --max-workers 4
```

Standard local path:

```text
/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local
```

Check:

```bash
du -sh ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local
ls ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local/model-*.safetensors | wc -l
ls ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local | head
df -h ~
```

Expected output:

```text
69G    /home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local
14
```

The value `14` indicates that all of the model's `safetensors` shards are present.

### 5. If `/home` does not have enough space

During the download an error like this may appear:

```text
Not enough free disk space to download the file
```

Check the space:

```bash
df -h ~ ~/hf_cache /tmp 2>/dev/null
```

Then look at what is taking up the home:

```bash
du -h --max-depth=1 ~ 2>/dev/null | sort -h | tail -n 20
```

In the real setup the space was taken up mainly by `~/hf_cache`, `~/venvs`, and
`~/.cache`. The rebuildable caches you can remove without touching the already-installed
environments are:

```bash
rm -rf ~/.cache/uv
rm -rf ~/.cache/pip
```

If you have an incomplete download of Qwen2.5-Coder, remove it before retrying:

```bash
rm -rf ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local
rm -rf ~/hf_cache/hub/models--Qwen--Qwen2.5-Coder-32B-Instruct
```

If you need more space, check the environments:

```bash
du -h --max-depth=1 ~/venvs 2>/dev/null | sort -h
```

Do not delete `~/venvs/vllm-qwen36-cu129`, because it is the environment used by this
guide. In the real setup old environments were removed, such as:

```bash
rm -rf ~/venvs/vllm
rm -rf ~/venvs/vllm-qwen36
```

If you already have the Qwen3.6 local copy in `~/hf_cache/models--Qwen--Qwen3.6-27B-local`,
you can remove the duplicated hub cache:

```bash
rm -rf ~/hf_cache/hub/models--Qwen--Qwen3.6-27B
```

Before relaunching the Qwen2.5-Coder download, try to have at least `65-70G` free:

```bash
df -h ~
```

## Standard 32k mode

Use this mode for the first start and to verify that everything works.

### 1. Request 2 GPUs

From the login node:

```bash
srun \
  --partition=gpuq \
  -A did_tesi_nlp_330 \
  --ntasks=1 \
  --cpus-per-task=12 \
  --gpus-per-task=2 \
  --time=06:00:00 \
  --pty bash
```

When it starts, the prompt becomes `gnode...`.

Check:

```bash
hostname
nvidia-smi
echo "$CUDA_VISIBLE_DEVICES"
```

### 2. Verify vLLM on the GPU node

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

python - <<'PY'
import torch, vllm
print("cuda_available:", torch.cuda.is_available())
print("device_count:", torch.cuda.device_count())
print("gpu0:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else None)
print("torch cuda:", torch.version.cuda)
print("vllm:", vllm.__version__)
PY
```

Good output:

```text
cuda_available: True
device_count: 2
gpu0: NVIDIA A100-SXM4-80GB
vllm: 0.20.1
```

### 3. Start vLLM standard 32k

On the GPU node:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

vllm serve ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local \
  --served-model-name Qwen/Qwen2.5-Coder-32B-Instruct \
  --host 0.0.0.0 \
  --port 8004 \
  --dtype bfloat16 \
  --max-model-len 32768 \
  --gpu-memory-utilization 0.90 \
  --tensor-parallel-size 2
```

Wait for:

```text
Application startup complete.
```

Notes:

- do not use `--reasoning-parser qwen3`, because this model is Qwen2.5-Coder, not Qwen3;
- `--served-model-name` lets MASS and the `curl` tests use the Hugging Face name instead of
  the local path.

### 4. Open the SSH tunnel from the Mac

In a new Mac terminal, replace `gnodeXX` with the real node:

```bash
ssh -L 8004:gnodeXX:8004 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

Leave the tunnel terminal open.

### 5. Test from the Mac

List models:

```bash
curl http://localhost:8004/v1/models
```

Chat:

```bash
curl http://localhost:8004/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen2.5-Coder-32B-Instruct",
    "messages": [{"role": "user", "content": "Write exactly: Qwen2.5 Coder up and running"}],
    "max_tokens": 80,
    "temperature": 0.2
  }'
```

Expected response:

```text
Qwen2.5 Coder up and running
```

## Wide 128k mode with YaRN

Use this mode when you need more context for long multi-agent experiments.

### 1. Create a separate copy of the model

From the login node:

```bash
cp -r \
  ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local \
  ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-128k-yarn-local
```

Wide local path:

```text
/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-128k-yarn-local
```

### 2. Edit `config.json` for YaRN

Open:

```bash
nano ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-128k-yarn-local/config.json
```

Add this key at the top level of the JSON:

```json
"rope_scaling": {
  "factor": 4.0,
  "original_max_position_embeddings": 32768,
  "type": "yarn"
}
```

Example: if `config.json` ends with:

```json
  "vocab_size": 152064
}
```

it must become:

```json
  "vocab_size": 152064,
  "rope_scaling": {
    "factor": 4.0,
    "original_max_position_embeddings": 32768,
    "type": "yarn"
  }
}
```

Verify that the JSON is valid:

```bash
python -m json.tool \
  ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-128k-yarn-local/config.json \
  >/dev/null
```

If it prints nothing, the JSON is valid.

### 3. Request 2 GPUs

```bash
srun \
  --partition=gpuq \
  -A did_tesi_nlp_330 \
  --ntasks=1 \
  --cpus-per-task=12 \
  --gpus-per-task=2 \
  --time=06:00:00 \
  --pty bash
```

### 4. Start vLLM wide 128k

On the GPU node:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

vllm serve ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-128k-yarn-local \
  --served-model-name Qwen/Qwen2.5-Coder-32B-Instruct-128K \
  --host 0.0.0.0 \
  --port 8004 \
  --dtype bfloat16 \
  --max-model-len 131072 \
  --gpu-memory-utilization 0.90 \
  --tensor-parallel-size 2
```

If it OOMs, try in this order:

```bash
--gpu-memory-utilization 0.95
```

or reduce the context:

```bash
--max-model-len 65536
```

For 64k you can use the same YaRN copy, but in the MASS config you will have to set
`max_context: 65536`.

### 5. Wide test from the Mac

Tunnel:

```bash
ssh -L 8004:gnodeXX:8004 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

Test:

```bash
curl http://localhost:8004/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen2.5-Coder-32B-Instruct-128K",
    "messages": [{"role": "user", "content": "Write exactly: Qwen2.5 Coder 128K up and running"}],
    "max_tokens": 80,
    "temperature": 0.2
  }'
```

## MASS configuration

In the MASS project's `.env` file on the Mac add:

```bash
LOCAL_QWEN25_CODER_API_KEY=dummy
```

### Standard 32k config

In the MASS repository the following was created:

```text
configs/models_local_qwen25_coder_32b_hpc_vllm.yaml
```

The config uses:

```yaml
model: Qwen/Qwen2.5-Coder-32B-Instruct
api_key_env: LOCAL_QWEN25_CODER_API_KEY
base_url: http://localhost:8004/v1
max_context: 32768
```

Limits used in the standard config:

- `requirement_analyzer`: `max_tokens: 8192`
- `architect`: `max_tokens: 12288`
- `planning_reviewer`: `max_tokens: 8192`
- `coder`: `max_tokens: 16384`
- `reviewer`: `max_tokens: 8192`
- `test_writer`: `max_tokens: 16384`
- `parameter_solver`: `max_tokens: 8192`
- `parameter_repairer`: `max_tokens: 8192`

These values are more conservative than the old wide Qwen3.6 config, because the standard
server starts at `--max-model-len 32768`.

### Wide 128k config

Create:

```text
configs/models_local_qwen25_coder_32b_hpc_vllm_128k.yaml
```

Use this base:

```yaml
provider: openai_compatible
model: Qwen/Qwen2.5-Coder-32B-Instruct-128K
api_key_env: LOCAL_QWEN25_CODER_API_KEY
base_url: http://localhost:8004/v1
temperature: 0.0
max_tokens: 32768
request_timeout_seconds: 3600
hard_timeout_seconds: 3630
max_attempts: 1
capabilities:
  supports_tools: false
  supports_json: true
  supports_system_prompt: true
  max_context: 131072
```

Rule of thumb:

- use the 32k config if you want more stable comparisons and medium prompts;
- use the 128k config when you know MASS will pass many artifacts to the agents.

## Starting MASS

From the CLI:

```bash
python -m app.main \
  --models-config configs/models_local_qwen25_coder_32b_hpc_vllm.yaml \
  --task "Build a CLI TODO app with tests"
```

For the wide version:

```bash
python -m app.main \
  --models-config configs/models_local_qwen25_coder_32b_hpc_vllm_128k.yaml \
  --task "Build a CLI TODO app with tests"
```

ProjectEval benchmark:

```bash
python -m app.benchmark.projecteval_runner \
  --models-config configs/models_local_qwen25_coder_32b_hpc_vllm_128k.yaml \
  --system-config configs/system.yaml \
  --projecteval-root external/ProjectEval \
  --archive-root benchmark_archives/projecteval \
  --level 2 \
  --mode direct \
  --project-ids 1
```

If you use the Streamlit UI, select the config in the "Models config" field.

## Usage after setup

This is the short procedure to use when the model is already downloaded and you just want
to restart the server for a new experiment session.

### 1. Connect to the login node

From the Mac, with the VPN active:

```bash
ssh -l g.dambrosio65@studenti.unisa.it lnode.hpc.unisa.it
```

Activate the environment:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate
```

Check for any already-active jobs:

```bash
squeue -u "$USER"
```

If there is an old job to stop:

```bash
scancel JOBID
```

### 2. Start the server in batch

If the script already exists:

```bash
ls -l ~/run_vllm_qwen25_coder_32b.sbatch
```

Launch it:

```bash
sbatch ~/run_vllm_qwen25_coder_32b.sbatch
```

Expected output:

```text
Submitted batch job 491892
```

Replace `491892` with your real `JOBID` in the following commands.

### 3. Check node and status

```bash
squeue -j 491892 -o "%.18i %.2t %.10M %.20N %R"
```

Good example:

```text
             JOBID ST       TIME             NODELIST NODELIST(REASON)
            491892  R       0:16              gnode06 gnode06
```

Alternatively, when the job starts, the script saves the node here:

```bash
cat ~/mass_vllm_qwen25_node.txt
```

### 4. Wait until vLLM is ready

```bash
tail -f ~/mass_vllm_logs/qwen25-vllm-491892.out
```

Wait for:

```text
Application startup complete.
```

Then exit `tail` with `Ctrl+C`. This does not stop the server.

### 5. Open the tunnel from the Mac

This command must be run on the Mac, not inside SSH. Replace `gnode06` with the real node:

```bash
ssh -L 8004:gnode06:8004 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

Leave the tunnel terminal open while you use MASS.

### 6. Test from the Mac

In another Mac terminal:

```bash
curl http://localhost:8004/v1/models
```

Then:

```bash
curl http://localhost:8004/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen2.5-Coder-32B-Instruct",
    "messages": [{"role": "user", "content": "Write exactly: Qwen2.5 Coder up and running"}],
    "max_tokens": 80,
    "temperature": 0.2
  }'
```

If it responds, MASS can use:

```text
configs/models_local_qwen25_coder_32b_hpc_vllm.yaml
```

### 7. What stays on if you close the Mac

The batch job and the vLLM server stay active on the cluster until the 6 hours expire, even
if you close SSH, shut down the Mac, or close the tunnel.

When you turn the Mac back on, reopen:

1. The FortiClient VPN.
2. The SSH tunnel to the same node, if the job is still active.

To check:

```bash
squeue -j 491892
```

To stop before the 6 hours:

```bash
scancel 491892
```

## Batch mode with `sbatch`

Use `sbatch` if you want the server to stay active even after closing SSH or the terminal.

If you have an interactive server started with `srun --pty bash`, stop it before launching
the batch:

1. In the terminal where `vllm serve` runs, press `Ctrl+C`.
2. When the GPU node prompt returns, run:

   ```bash
   exit
   ```

3. Verify from the login node:

   ```bash
   squeue -u "$USER"
   ```

### Standard 32k batch

From the login node:

```bash
mkdir -p ~/mass_vllm_logs
```

Create the script:

```bash
cat > ~/run_vllm_qwen25_coder_32b.sbatch <<'EOF'
#!/usr/bin/env bash
#SBATCH --job-name=mass-vllm-qwen25
#SBATCH --partition=gpuq
#SBATCH -A did_tesi_nlp_330
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=12
#SBATCH --gpus-per-task=2
#SBATCH --time=06:00:00
#SBATCH --output=/home/G.DAMBROSIO65/mass_vllm_logs/qwen25-vllm-%j.out
#SBATCH --error=/home/G.DAMBROSIO65/mass_vllm_logs/qwen25-vllm-%j.err

set -euo pipefail

hostname | tee ~/mass_vllm_qwen25_node.txt

source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

vllm serve ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local \
  --served-model-name Qwen/Qwen2.5-Coder-32B-Instruct \
  --host 0.0.0.0 \
  --port 8004 \
  --dtype bfloat16 \
  --max-model-len 32768 \
  --gpu-memory-utilization 0.90 \
  --tensor-parallel-size 2
EOF
```

Launch:

```bash
sbatch ~/run_vllm_qwen25_coder_32b.sbatch
```

### Wide 128k batch

Create the script:

```bash
cat > ~/run_vllm_qwen25_coder_32b_128k.sbatch <<'EOF'
#!/usr/bin/env bash
#SBATCH --job-name=mass-vllm-qwen25-128k
#SBATCH --partition=gpuq
#SBATCH -A did_tesi_nlp_330
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=12
#SBATCH --gpus-per-task=2
#SBATCH --time=06:00:00
#SBATCH --output=/home/G.DAMBROSIO65/mass_vllm_logs/qwen25-128k-vllm-%j.out
#SBATCH --error=/home/G.DAMBROSIO65/mass_vllm_logs/qwen25-128k-vllm-%j.err

set -euo pipefail

hostname | tee ~/mass_vllm_qwen25_node.txt

source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

vllm serve ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-128k-yarn-local \
  --served-model-name Qwen/Qwen2.5-Coder-32B-Instruct-128K \
  --host 0.0.0.0 \
  --port 8004 \
  --dtype bfloat16 \
  --max-model-len 131072 \
  --gpu-memory-utilization 0.90 \
  --tensor-parallel-size 2
EOF
```

Launch:

```bash
sbatch ~/run_vllm_qwen25_coder_32b_128k.sbatch
```

### Batch job check

Check the status:

```bash
squeue -u "$USER"
```

Read the node:

```bash
cat ~/mass_vllm_qwen25_node.txt
```

Follow the logs, replacing `JOBID`:

```bash
tail -f ~/mass_vllm_logs/qwen25-vllm-JOBID.out
tail -n 120 ~/mass_vllm_logs/qwen25-vllm-JOBID.err
```

For the wide variant:

```bash
tail -f ~/mass_vllm_logs/qwen25-128k-vllm-JOBID.out
tail -n 120 ~/mass_vllm_logs/qwen25-128k-vllm-JOBID.err
```

Wait for:

```text
Application startup complete.
```

Then open the tunnel from the Mac to the indicated node.

Stop the server:

```bash
scancel JOBID
```

## 1 GPU variant

If you only have one A100 80GB, you can try the standard 32k setup without tensor parallel:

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

Start:

```bash
vllm serve ~/hf_cache/models--Qwen--Qwen2.5-Coder-32B-Instruct-local \
  --served-model-name Qwen/Qwen2.5-Coder-32B-Instruct \
  --host 0.0.0.0 \
  --port 8004 \
  --dtype bfloat16 \
  --max-model-len 32768 \
  --gpu-memory-utilization 0.90
```

For the 128k mode, use 2 GPUs. A single GPU might not be enough for weights, KV cache, and
the concurrency of the multi-agent system.

## Operational checklist

Before starting MASS:

1. FortiClient VPN active.
2. SLURM job active on `gpuq`.
3. `vllm serve` server started on the GPU node.
4. Log with `Application startup complete`.
5. SSH tunnel open from the Mac:

   ```bash
   ssh -L 8004:gnodeXX:8004 \
     -l g.dambrosio65@studenti.unisa.it \
     lnode.hpc.unisa.it
   ```

6. `curl http://localhost:8004/v1/models` test working.
7. MASS `.env` contains:

   ```bash
   LOCAL_QWEN25_CODER_API_KEY=dummy
   ```

8. MASS config consistent with the server:
   - 32k server → `max_context: 32768`;
   - 128k server → `max_context: 131072`;
   - standard model → `Qwen/Qwen2.5-Coder-32B-Instruct`;
   - wide model → `Qwen/Qwen2.5-Coder-32B-Instruct-128K`.

## Troubleshooting

### `curl /v1/models` does not respond

Check:

```bash
squeue -u "$USER"
cat ~/mass_vllm_qwen25_node.txt
```

Then verify that the tunnel points to the right node:

```bash
ssh -L 8004:gnodeXX:8004 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

### The server says the requested model does not exist

Check the name used in the request:

- standard server:

  ```text
  Qwen/Qwen2.5-Coder-32B-Instruct
  ```

- wide server:

  ```text
  Qwen/Qwen2.5-Coder-32B-Instruct-128K
  ```

It must match `--served-model-name` and `model:` in the MASS config.

### OOM at 128k startup

Try:

```bash
--gpu-memory-utilization 0.95
```

If it is not enough, reduce:

```bash
--max-model-len 65536
```

and use a MASS config with:

```yaml
max_context: 65536
```

### The responses are slow

It is normal for long prompts and many agents. To reduce latency:

- use the 32k config when long-context is not needed;
- reduce `max_tokens` in the roles that do not need to produce long code;
- avoid launching too many concurrent runs on the same server;
- use `sbatch` to avoid the server dying if you close the terminal.

### JSON mode is not perfect

The MASS config can indicate:

```yaml
supports_json: true
```

but local models can still produce extra text in difficult cases. If it happens often,
reduce the temperature to `0.0`, limit unnecessary output, and use the repairers already
present in the workflow.

## Sources

- Hugging Face model card: `Qwen/Qwen2.5-Coder-32B-Instruct`
- vLLM OpenAI-compatible server documentation
- Local MASS guide: `doc/qwen36_hpc_vllm_setup.md`
