# MiniMax-M2.7 on UNISA HPC with vLLM

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/minimax_m27_hpc_vllm_setup.md)

This guide describes the working configuration to serve `MiniMaxAI/MiniMax-M2.7` on the
UNISA HPC cluster using vLLM, with an OpenAI-compatible endpoint reachable from MASS.

> ⚠️ **Note.** The commands below contain personal, environment-specific details of the
> UNISA HPC account (SSH login, home/BeeGFS paths, SLURM account). Adapt them to your own
> account. Never paste Hugging Face tokens into chat or documentation files.

Result achieved:

- model: `MiniMaxAI/MiniMax-M2.7`
- quantization: official FP8/F8_E4M3 checkpoint
- backend: vLLM `0.22.1rc1.dev16+ge9499996d.cu129`
- PyTorch: `2.11.0+cu129`
- GPU: 4 × NVIDIA A100-SXM4 80GB
- partition: `gpuq`
- SLURM account: `did_tesi_nlp_330`
- tested node: `gnode04`
- remote port: `8004`
- local Mac endpoint: `http://localhost:8004/v1`
- tested server context: `131072` tokens
- observed KV cache: `244,576` tokens
- observed maximum concurrency for `131072`-token requests: `1.87x`
- local model: `/mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7`
- Hugging Face cache: `/mnt/beegfs/g.dambrosio65/hf_cache`
- vLLM cache: `/mnt/beegfs/g.dambrosio65/vllm_cache`

Important note: the model and the caches must live on BeeGFS, not in the home. The home is
mounted with an effective quota/space of about `200G`; the downloaded MiniMax model takes
about `215G`.

## Setup from scratch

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

### 2. Check BeeGFS

Check the mounted filesystems:

```bash
df -h
mount | grep -Ei 'bgfs|beegfs|lustre|gpfs|scratch|work'
```

In the real setup the distributed filesystem is:

```text
/mnt/beegfs
```

Observed output:

```text
beegfs_nodev    5.4P  105T  5.3P   2% /mnt/beegfs
```

Verify that you can write:

```bash
whoami
id
ls -ld /mnt/beegfs
touch /mnt/beegfs/test_write_$USER && rm /mnt/beegfs/test_write_$USER
```

### 3. Create the folders on BeeGFS

```bash
export BGFS_ROOT=/mnt/beegfs/g.dambrosio65
mkdir -p "$BGFS_ROOT"/{hf_cache,models,vllm_cache,tmp}
ls -ld "$BGFS_ROOT" "$BGFS_ROOT"/{hf_cache,models,vllm_cache,tmp}
df -h "$BGFS_ROOT"
```

### 4. Create the dedicated venv

To avoid breaking the already-working Qwen environments, use a separate venv:

```bash
source ~/venvs/vllm-qwen36-cu129/bin/activate
python -m pip install -U virtualenv
python -m virtualenv ~/venvs/vllm-minimax-m27
deactivate

source ~/venvs/vllm-minimax-m27/bin/activate
python -m pip install -U pip uv
python --version
which python
```

### 5. Install CUDA 12.9 PyTorch

```bash
source ~/venvs/vllm-minimax-m27/bin/activate

python -m uv pip install torch torchvision torchaudio \
  --index-url https://download.pytorch.org/whl/cu129
```

Verify:

```bash
python - <<'PY'
import torch
print("torch:", torch.__version__)
print("torch cuda:", torch.version.cuda)
print("cuda available:", torch.cuda.is_available())
PY
```

On the login node `cuda available: False` is normal. The important thing is:

```text
torch: 2.11.0+cu129
torch cuda: 12.9
```

### 6. Install vLLM cu129

In the real setup, installing vLLM with generic indexes led to a wheel that looked for
CUDA 13:

```text
ImportError: libcudart.so.13: cannot open shared object file
```

The solution is to install the `cu129` vLLM wheel directly:

```bash
source ~/venvs/vllm-minimax-m27/bin/activate

python -m uv pip install -U \
  "https://wheels.vllm.ai/e9499996df8968f473db1f6bc7ec31207022aea0/vllm-0.22.1rc1.dev16%2Bge9499996d.cu129-cp38-abi3-manylinux_2_28_x86_64.whl" \
  --extra-index-url https://download.pytorch.org/whl/cu129
```

Also install Hugging Face Hub, Xet, and Transformers from Git:

```bash
python -m uv pip install -U huggingface_hub hf_transfer hf-xet \
  git+https://github.com/huggingface/transformers.git
```

Verify:

```bash
python - <<'PY'
import torch
print("torch:", torch.__version__)
print("torch cuda:", torch.version.cuda)
print("cuda available:", torch.cuda.is_available())
try:
    import vllm
    print("vllm:", vllm.__version__)
    import vllm._C
    print("vllm._C: ok")
except Exception as e:
    print("vllm error:", repr(e))
try:
    import transformers
    print("transformers:", transformers.__version__)
except Exception as e:
    print("transformers error:", repr(e))
PY
```

Good output on the GPU node:

```text
torch: 2.11.0+cu129
torch cuda: 12.9
cuda available: True
vllm: 0.22.1rc1.dev16+ge9499996d
vllm._C: ok
```

### 7. Hugging Face login

Downloading without a token can be slow or unstable. Use a `Read` Hugging Face token.

Do not paste tokens in chat or documentation files. Log in from the terminal:

```bash
source ~/venvs/vllm-minimax-m27/bin/activate

export BGFS_ROOT=/mnt/beegfs/g.dambrosio65
export HF_HOME="$BGFS_ROOT/hf_cache"
export HUGGINGFACE_HUB_CACHE="$BGFS_ROOT/hf_cache/hub"

hf auth logout 2>/dev/null || true
hf auth login
```

When it asks:

```text
Add token as git credential? [y/N]:
```

answer:

```text
n
```

Good output:

```text
Token is valid (permission: read).
Login successful.
```

### 8. Download MiniMax-M2.7 to BeeGFS

`MiniMaxAI/MiniMax-M2.7` is already the official FP8/F8_E4M3 checkpoint. There is no need
to look for a GGUF Q4/Q5 for this setup.

```bash
source ~/venvs/vllm-minimax-m27/bin/activate

export BGFS_ROOT=/mnt/beegfs/g.dambrosio65
export HF_HOME="$BGFS_ROOT/hf_cache"
export HUGGINGFACE_HUB_CACHE="$BGFS_ROOT/hf_cache/hub"
unset HF_HUB_ENABLE_HF_TRANSFER
export HF_XET_HIGH_PERFORMANCE=1

hf download MiniMaxAI/MiniMax-M2.7 \
  --local-dir "$BGFS_ROOT/models/MiniMax-M2.7" \
  --max-workers 2
```

Note: if the download is interrupted, relaunch the same command with the same `HF_HOME`
and the same `--local-dir`. The progress bar may seem to restart from zero, but
already-complete files are skipped and incomplete chunks are resumed when possible.

With very large files, `--max-workers 2` was more stable than `--max-workers 8`.

### 9. Verify the download

```bash
du -sh /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7
find /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7 -maxdepth 1 -type f | wc -l
find /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7 -maxdepth 1 -name "model-*.safetensors" | wc -l
find /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7 -name "*.incomplete" -o -name "*.lock" -o -name "*.part"
ls -lh /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7 | head -40
```

Observed output:

```text
215G    /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7
138
125
```

The shard names go up to `of-00130`, but in the real setup the index uses `125` shards.
Always verify the index:

```bash
cd /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7

python - <<'PY'
import json
from pathlib import Path
idx = json.loads(Path("model.safetensors.index.json").read_text())
files = sorted(set(idx.get("weight_map", {}).values()))
missing = [f for f in files if not Path(f).exists()]
print("index_files:", len(files))
print("index_missing:", len(missing))
print("\n".join(missing[:20]) if missing else "index ok")
PY
```

Good output:

```text
index_files: 125
index_missing: 0
index ok
```

### 10. Request 4 A100s

The `gpuq` partition has an observed maximum limit of `07:00:00`. If you ask for
`08:00:00`, Slurm leaves the job pending with:

```text
(PartitionTimeLimit)
```

Use:

```bash
srun \
  --partition=gpuq \
  -A did_tesi_nlp_330 \
  --ntasks=1 \
  --cpus-per-task=24 \
  --gres=gpu:a100:4 \
  --time=07:00:00 \
  --pty bash
```

When it starts, the prompt becomes `gnode...`.

Check:

```bash
hostname
echo "$CUDA_VISIBLE_DEVICES"
nvidia-smi
```

Good output:

```text
gnode04
0,1,2,3
NVIDIA A100-SXM4-80GB
```

### 11. Verify Python and GPU on the node

On the GPU node:

```bash
source ~/venvs/vllm-minimax-m27/bin/activate

export BGFS_ROOT=/mnt/beegfs/g.dambrosio65
export HF_HOME="$BGFS_ROOT/hf_cache"
export HUGGINGFACE_HUB_CACHE="$BGFS_ROOT/hf_cache/hub"
export VLLM_CACHE_ROOT="$BGFS_ROOT/vllm_cache"
export HF_XET_HIGH_PERFORMANCE=1

python - <<'PY'
import torch, vllm, transformers
print("torch:", torch.__version__)
print("torch cuda:", torch.version.cuda)
print("cuda available:", torch.cuda.is_available())
print("gpu count:", torch.cuda.device_count())
for i in range(torch.cuda.device_count()):
    print(i, torch.cuda.get_device_name(i))
print("vllm:", vllm.__version__)
print("transformers:", transformers.__version__)
PY
```

Good output:

```text
torch: 2.11.0+cu129
torch cuda: 12.9
cuda available: True
gpu count: 4
0 NVIDIA A100-SXM4-80GB
1 NVIDIA A100-SXM4-80GB
2 NVIDIA A100-SXM4-80GB
3 NVIDIA A100-SXM4-80GB
vllm: 0.22.0 or 0.22.1rc1.dev16+ge9499996d
```

### 12. Configure the CUDA toolkit

vLLM may need `nvcc` to compile kernels during profiling/warmup. Without this
configuration it can fail with:

```text
Could not find nvcc and default cuda_home='/usr/local/cuda' doesn't exist
```

On the GPU node:

```bash
export CUDA_HOME=/cm/shared/apps/cuda12.8/toolkit/12.8.0
export CUDA_PATH="$CUDA_HOME"
export PATH="$CUDA_HOME/bin:$CUDA_HOME/nvvm/bin:$PATH"
export LD_LIBRARY_PATH="$CUDA_HOME/targets/x86_64-linux/lib:$CUDA_HOME/nvvm/lib64:${LD_LIBRARY_PATH:-}"
export CPATH="$CUDA_HOME/targets/x86_64-linux/include:${CPATH:-}"
export C_INCLUDE_PATH="$CPATH"
export CPLUS_INCLUDE_PATH="$CPATH"

which nvcc
nvcc --version
```

Good output:

```text
/cm/shared/apps/cuda12.8/toolkit/12.8.0/bin/nvcc
Cuda compilation tools, release 12.8
```

### 13. Start vLLM

On the GPU node:

```bash
source ~/venvs/vllm-minimax-m27/bin/activate

export BGFS_ROOT=/mnt/beegfs/g.dambrosio65
export HF_HOME="$BGFS_ROOT/hf_cache"
export HUGGINGFACE_HUB_CACHE="$BGFS_ROOT/hf_cache/hub"
export VLLM_CACHE_ROOT="$BGFS_ROOT/vllm_cache"
export HF_XET_HIGH_PERFORMANCE=1
export SAFETENSORS_FAST_GPU=1

export CUDA_HOME=/cm/shared/apps/cuda12.8/toolkit/12.8.0
export CUDA_PATH="$CUDA_HOME"
export PATH="$CUDA_HOME/bin:$CUDA_HOME/nvvm/bin:$PATH"
export LD_LIBRARY_PATH="$CUDA_HOME/targets/x86_64-linux/lib:$CUDA_HOME/nvvm/lib64:${LD_LIBRARY_PATH:-}"
export CPATH="$CUDA_HOME/targets/x86_64-linux/include:${CPATH:-}"
export C_INCLUDE_PATH="$CPATH"
export CPLUS_INCLUDE_PATH="$CPATH"

vllm serve "$BGFS_ROOT/models/MiniMax-M2.7" \
  --host 0.0.0.0 \
  --port 8004 \
  --trust-remote-code \
  --tensor-parallel-size 4 \
  --max-model-len 131072 \
  --gpu-memory-utilization 0.90 \
  --enable-auto-tool-choice \
  --tool-call-parser minimax_m2 \
  --reasoning-parser minimax_m2_append_think \
  --compilation-config '{"cudagraph_mode":"PIECEWISE"}'
```

The first start can take several minutes: it loads about `215G` from BeeGFS, profiles
memory, compiles kernels, and captures CUDA graphs.

Good output:

```text
GPU KV cache size: 244,576 tokens
Maximum concurrency for 131,072 tokens per request: 1.87x
Starting vLLM server on http://0.0.0.0:8004
Application startup complete.
```

Note: the following warning did not block the server:

```text
Auto-initialization of reasoning token IDs failed.
```

## Test from the Mac

### 1. Open the SSH tunnel

In a new Mac terminal, replacing `gnode04` with the real node:

```bash
ssh -L 8004:gnode04:8004 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

Leave the tunnel terminal open while you use MASS.

### 2. Test the endpoint

From another Mac terminal:

```bash
curl http://localhost:8004/v1/models
```

Chat:

```bash
curl http://localhost:8004/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "/mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7",
    "messages": [{"role": "user", "content": "Write exactly: MiniMax up and running now"}],
    "max_tokens": 80,
    "temperature": 1.0,
    "top_p": 0.95
  }'
```

## MASS configuration

Recommended config:

```text
configs/models_local_minimax_m27_hpc_vllm.yaml
```

Base content:

```yaml
defaults: &defaults
  provider: openai_compatible
  model: /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7
  api_key_env: LOCAL_MINIMAX_API_KEY
  base_url: http://localhost:8004/v1
  max_tokens: 16384
  temperature: 1.0
  capabilities:
    supports_json: true
    max_context: 131072

roles:
  requirement_analyzer: *defaults
  architect: *defaults
  planning_reviewer: *defaults
  coder:
    <<: *defaults
    max_tokens: 32768
  reviewer: *defaults
  test_writer: *defaults
  browser_test_writer: *defaults
  parameter_solver: *defaults
  parameter_repairer: *defaults
```

In the MASS project's `.env` file:

```bash
LOCAL_MINIMAX_API_KEY=dummy
```

## Quick interactive usage

This is the short procedure for when the setup is already done and you just want to
restart the server.

### 1. Connect to the login node

```bash
ssh -l g.dambrosio65@studenti.unisa.it lnode.hpc.unisa.it
```

### 2. Check existing jobs

```bash
squeue -u "$USER"
```

If you need to stop an old job:

```bash
scancel JOBID
```

### 3. Request 4 A100s

```bash
srun \
  --partition=gpuq \
  -A did_tesi_nlp_330 \
  --ntasks=1 \
  --cpus-per-task=24 \
  --gres=gpu:a100:4 \
  --time=07:00:00 \
  --pty bash
```

Note the node:

```bash
hostname
```

### 4. Start vLLM

On the GPU node:

```bash
source ~/venvs/vllm-minimax-m27/bin/activate

export BGFS_ROOT=/mnt/beegfs/g.dambrosio65
export HF_HOME="$BGFS_ROOT/hf_cache"
export HUGGINGFACE_HUB_CACHE="$BGFS_ROOT/hf_cache/hub"
export VLLM_CACHE_ROOT="$BGFS_ROOT/vllm_cache"
export HF_XET_HIGH_PERFORMANCE=1
export SAFETENSORS_FAST_GPU=1

export CUDA_HOME=/cm/shared/apps/cuda12.8/toolkit/12.8.0
export CUDA_PATH="$CUDA_HOME"
export PATH="$CUDA_HOME/bin:$CUDA_HOME/nvvm/bin:$PATH"
export LD_LIBRARY_PATH="$CUDA_HOME/targets/x86_64-linux/lib:$CUDA_HOME/nvvm/lib64:${LD_LIBRARY_PATH:-}"
export CPATH="$CUDA_HOME/targets/x86_64-linux/include:${CPATH:-}"
export C_INCLUDE_PATH="$CPATH"
export CPLUS_INCLUDE_PATH="$CPATH"

vllm serve "$BGFS_ROOT/models/MiniMax-M2.7" \
  --host 0.0.0.0 \
  --port 8004 \
  --trust-remote-code \
  --tensor-parallel-size 4 \
  --max-model-len 131072 \
  --gpu-memory-utilization 0.90 \
  --enable-auto-tool-choice \
  --tool-call-parser minimax_m2 \
  --reasoning-parser minimax_m2_append_think \
  --compilation-config '{"cudagraph_mode":"PIECEWISE"}'
```

Leave this terminal open.

### 5. Open the tunnel from the Mac

In a Mac terminal, replacing `gnode04` with the real node:

```bash
ssh -L 8004:gnode04:8004 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

### 6. Quick test

From the Mac:

```bash
curl http://localhost:8004/v1/models
```

## Batch mode with sbatch

Use `sbatch` if you want the server to stay active even after closing SSH, the Mac, or the
terminal.

With `srun --pty bash`, the process stays tied to the interactive terminal. With `sbatch`,
instead, Slurm takes over the job: when the GPU node is assigned, it starts `vllm serve` on
its own and keeps it active until the end of the requested time or until `scancel`.

### 1. Create the logs folder

From the login node:

```bash
mkdir -p ~/mass_vllm_logs
```

### 2. Create the Slurm script

```bash
cat > ~/run_vllm_minimax_m27.sbatch <<'EOF'
#!/usr/bin/env bash
#SBATCH --job-name=mass-vllm-minimax
#SBATCH --partition=gpuq
#SBATCH -A did_tesi_nlp_330
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=24
#SBATCH --gres=gpu:a100:4
#SBATCH --time=07:00:00
#SBATCH --output=/home/G.DAMBROSIO65/mass_vllm_logs/minimax-m27-%j.out
#SBATCH --error=/home/G.DAMBROSIO65/mass_vllm_logs/minimax-m27-%j.err

set -euo pipefail

hostname | tee /home/G.DAMBROSIO65/mass_vllm_minimax_node.txt

source /home/G.DAMBROSIO65/venvs/vllm-minimax-m27/bin/activate

export BGFS_ROOT=/mnt/beegfs/g.dambrosio65
export HF_HOME="$BGFS_ROOT/hf_cache"
export HUGGINGFACE_HUB_CACHE="$BGFS_ROOT/hf_cache/hub"
export VLLM_CACHE_ROOT="$BGFS_ROOT/vllm_cache"
export HF_XET_HIGH_PERFORMANCE=1
export SAFETENSORS_FAST_GPU=1

export CUDA_HOME=/cm/shared/apps/cuda12.8/toolkit/12.8.0
export CUDA_PATH="$CUDA_HOME"
export PATH="$CUDA_HOME/bin:$CUDA_HOME/nvvm/bin:$PATH"
export LD_LIBRARY_PATH="$CUDA_HOME/targets/x86_64-linux/lib:$CUDA_HOME/nvvm/lib64:${LD_LIBRARY_PATH:-}"
export CPATH="$CUDA_HOME/targets/x86_64-linux/include:${CPATH:-}"
export C_INCLUDE_PATH="$CPATH"
export CPLUS_INCLUDE_PATH="$CPATH"

vllm serve "$BGFS_ROOT/models/MiniMax-M2.7" \
  --host 0.0.0.0 \
  --port 8004 \
  --trust-remote-code \
  --tensor-parallel-size 4 \
  --max-model-len 131072 \
  --gpu-memory-utilization 0.90 \
  --enable-auto-tool-choice \
  --tool-call-parser minimax_m2 \
  --reasoning-parser minimax_m2_append_think \
  --compilation-config '{"cudagraph_mode":"PIECEWISE"}'
EOF
```

Check:

```bash
ls -l ~/run_vllm_minimax_m27.sbatch
```

### 3. Submit the job

```bash
sbatch ~/run_vllm_minimax_m27.sbatch
```

Expected output:

```text
Submitted batch job 123456
```

From this moment you can close SSH: the job stays queued or running on the cluster.

### 4. Check the job and node

```bash
squeue -j 123456
```

When the status is `R`, read the node:

```bash
cat ~/mass_vllm_minimax_node.txt
```

Or:

```bash
squeue -j 123456 -o "%.18i %.2t %.10M %.20N %R"
```

### 5. Follow the logs

Replace `123456` with the real job:

```bash
tail -f ~/mass_vllm_logs/minimax-m27-123456.out
tail -n 120 ~/mass_vllm_logs/minimax-m27-123456.err
```

Wait for:

```text
Application startup complete.
```

Then you can exit `tail` with `Ctrl+C`. The server stays active in the batch job.

### 6. Open the tunnel from the Mac

With the VPN active, replace `gnodeXX` with the real node:

```bash
ssh -L 8004:gnodeXX:8004 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

The tunnel is only needed to use MASS from the Mac. If you close the tunnel, the batch
server on the cluster stays alive until the job expires or `scancel`.

### 7. Stop the batch

From the login node:

```bash
scancel 123456
```

## How to stop everything

### Interactive mode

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

### Batch mode

1. Stop the benchmark/MASS.
2. Close the SSH tunnel from the Mac.
3. Cancel the job:

   ```bash
   scancel JOBID
   ```

## Common problems

### Job pending with PartitionTimeLimit

Symptom:

```text
(PartitionTimeLimit)
```

Cause: `gpuq` does not accept `--time=08:00:00`.

Solution:

```bash
--time=07:00:00
```

### vLLM wheel looks for CUDA 13

Symptom:

```text
ImportError: libcudart.so.13: cannot open shared object file
```

Solution: install the direct `cu129` wheel:

```bash
python -m uv pip uninstall -y vllm
python -m uv pip install -U \
  "https://wheels.vllm.ai/e9499996df8968f473db1f6bc7ec31207022aea0/vllm-0.22.1rc1.dev16%2Bge9499996d.cu129-cp38-abi3-manylinux_2_28_x86_64.whl" \
  --extra-index-url https://download.pytorch.org/whl/cu129
```

### Worker fails due to missing nvcc

Symptom:

```text
Could not find nvcc and default cuda_home='/usr/local/cuda' doesn't exist
```

Solution:

```bash
export CUDA_HOME=/cm/shared/apps/cuda12.8/toolkit/12.8.0
export CUDA_PATH="$CUDA_HOME"
export PATH="$CUDA_HOME/bin:$CUDA_HOME/nvvm/bin:$PATH"
export LD_LIBRARY_PATH="$CUDA_HOME/targets/x86_64-linux/lib:$CUDA_HOME/nvvm/lib64:${LD_LIBRARY_PATH:-}"
export CPATH="$CUDA_HOME/targets/x86_64-linux/include:${CPATH:-}"
export C_INCLUDE_PATH="$CPATH"
export CPLUS_INCLUDE_PATH="$CPATH"
```

### Download seems to restart from zero

If you relaunch:

```bash
hf download MiniMaxAI/MiniMax-M2.7 \
  --local-dir "$BGFS_ROOT/models/MiniMax-M2.7" \
  --max-workers 2
```

the progress bar may restart from `0`, but it often only indicates the incomplete total of
the new session or of the current file. Check the real state with:

```bash
du -sh /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7
find /mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7 -name "*.incomplete" -o -name "*.lock" -o -name "*.part"
```

### The tunnel does not respond

From the Mac:

```bash
curl http://localhost:8004/v1/models
```

If it does not respond:

1. check that the job is still alive:

   ```bash
   squeue -u "$USER"
   ```

2. check the real node:

   ```bash
   cat ~/mass_vllm_minimax_node.txt
   ```

3. reopen the tunnel to the correct node:

   ```bash
   ssh -L 8004:gnodeXX:8004 \
     -l g.dambrosio65@studenti.unisa.it \
     lnode.hpc.unisa.it
   ```

## Quick batch-restart reminder

This is the mini guide to use when the setup is already done and you want to restart
MiniMax without keeping the SSH terminal open.

### 1. Launch the server from the login node

From the Mac:

```bash
ssh -l g.dambrosio65@studenti.unisa.it lnode.hpc.unisa.it
```

On the login node, if the script does not exist yet, first create it with the "Batch mode
with sbatch" section. Quick check:

```bash
ls -l ~/run_vllm_minimax_m27.sbatch
```

If you get:

```text
No such file or directory
```

you must first create the `~/run_vllm_minimax_m27.sbatch` script using the batch-section
block above.

If instead the script exists, launch it:

```bash
sbatch ~/run_vllm_minimax_m27.sbatch
```

Expected output:

```text
Submitted batch job 123456
```

### 2. Check when it starts

Replace `123456` with the real job:

```bash
squeue -j 123456
```

When `ST` becomes `R`, read the node:

```bash
cat ~/mass_vllm_minimax_node.txt
```

Or:

```bash
squeue -j 123456 -o "%.18i %.2t %.10M %.20N %R"
```

### 3. Wait until vLLM is ready

```bash
tail -f ~/mass_vllm_logs/minimax-m27-123456.out
```

Wait for:

```text
Application startup complete.
```

Then you can close `tail` with `Ctrl+C`. The server stays alive inside the Slurm job.

### 4. Open the tunnel from the Mac

In a Mac terminal, replace `gnodeXX` with the node read earlier:

```bash
ssh -L 8004:gnodeXX:8004 \
  -l g.dambrosio65@studenti.unisa.it \
  lnode.hpc.unisa.it
```

Leave only this tunnel open while you use MASS from the Mac. If you close the tunnel, the
server on the cluster stays on.

### 5. Quick test from the Mac

```bash
curl http://localhost:8004/v1/models
```

### 6. Use MASS with local MiniMax

MASS config:

```text
configs/models_local_minimax_m27_hpc_vllm.yaml
```

Required variable in `.env`:

```bash
LOCAL_MINIMAX_API_KEY=dummy
```

### 7. Use opencode with local MiniMax

The opencode global config contains the provider:

```text
local-minimax
```

Model string:

```text
local-minimax//mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7
```

Smoke test:

```bash
LOCAL_MINIMAX_API_KEY=dummy opencode run \
  --dir /tmp/opencode-local-minimax-smoke \
  --model 'local-minimax//mnt/beegfs/g.dambrosio65/models/MiniMax-M2.7' \
  --dangerously-skip-permissions \
  --format json \
  'Create a file hello.py that prints exactly: MiniMax local ok'
```

### 8. Stop the batch server

From the login node:

```bash
scancel 123456
squeue -u "$USER"
```
