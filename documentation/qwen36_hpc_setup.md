# Qwen 3.6 27B on UNISA HPC for MASS

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/qwen36_hpc_setup.md)

This guide summarizes the setup done to use `Qwen/Qwen3.6-27B` on the UNISA HPC cluster via
an A100 and connect it to MASS as an OpenAI-compatible endpoint.

> ⚠️ **Note.** The commands below contain personal, environment-specific details of the
> UNISA HPC account (SSH login, home paths, SLURM account). Adapt them to your own account.

## Setup

### 1. Cluster access

1. Enable the FortiClient VPN as indicated by the UNISA HPC guide.
2. From the Terminal on the Mac, connect to the login node:

   ```bash
   ssh -l g.dambrosio65@studenti.unisa.it lnode.hpc.unisa.it
   ```

3. Verify that you are on the login node:

   ```bash
   hostname
   ```

   Expected output: a node like `lnode01` or `lnode02`.

### 2. Verify SLURM account and GPU

1. Check the accounts associated with your user:

   ```bash
   sacctmgr show assoc user="$USER" format=User%35,Account%35,Partition%20,QOS%100
   ```

2. The correct thesis account found and used is:

   ```text
   did_tesi_nlp_330
   ```

3. Check the status of the partitions:

   ```bash
   sinfo
   ```

4. The partition useful for the NVIDIA A100s is:

   ```text
   gpuq
   ```

### 3. First interactive GPU test

To enter a GPU node through SLURM:

```bash
srun \
  --partition=gpuq \
  -A did_tesi_nlp_330 \
  --ntasks=1 \
  --cpus-per-task=8 \
  --gpus-per-task=1 \
  --time=00:30:00 \
  --pty bash
```

When the job starts, the prompt changes from `lnode...` to a node like `gnode07` or
`gnode14`.

Inside the GPU node we verified:

```bash
hostname
nvidia-smi
echo "$CUDA_VISIBLE_DEVICES"
```

The value of `CUDA_VISIBLE_DEVICES` indicates the GPU assigned by SLURM. Even if
`nvidia-smi` shows more physical GPUs, the CUDA processes only see the assigned one.

### 4. First attempt with vLLM

We created a Python environment for vLLM in the user home:

```bash
cd ~
mkdir -p ~/tools ~/venvs ~/hf_cache
python3 -m pip install --target ~/tools/virtualenv virtualenv
PYTHONPATH=~/tools/virtualenv python3 -m virtualenv ~/venvs/vllm
source ~/venvs/vllm/bin/activate
python -m pip install --upgrade pip
python -m pip install "vllm==0.11.0"
```

We then aligned the stack to CUDA 12.8, because the cluster has drivers compatible with
CUDA 12.8:

```bash
source ~/venvs/vllm/bin/activate
python - <<'PY'
import torch, vllm
print("torch:", torch.__version__)
print("torch cuda:", torch.version.cuda)
print("vllm:", vllm.__version__)
PY
```

Good output:

```text
torch: 2.8.0+cu128
torch cuda: 12.8
vllm: 0.11.0
```

With this environment we successfully tested a small model:

```bash
export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub
export VLLM_USE_FLASHINFER_SAMPLER=0

vllm serve Qwen/Qwen2.5-0.5B-Instruct \
  --host 0.0.0.0 \
  --port 8000 \
  --dtype bfloat16 \
  --max-model-len 4096 \
  --enforce-eager
```

This confirmed that:

- the A100 GPU works;
- the SSH tunnel works;
- MASS can talk to an OpenAI-compatible endpoint on `http://localhost:8000/v1`.

### 5. Why we did not use vLLM for Qwen 3.6 27B

`Qwen/Qwen3.6-27B` uses a new architecture (`qwen3_5`). The `vllm==0.11.0` stack does not
recognize it.

We tried a more recent vLLM stack, but that binary looked for CUDA 13 libraries:

```text
ImportError: libcudart.so.13: cannot open shared object file
```

The cluster instead exposes CUDA/drivers 12.8. To avoid compiling vLLM from source and
asking the admins for modules/containers, we chose an alternative path.

### 6. Solution used: Transformers server

We created a second environment dedicated to Qwen 3.6 via Hugging Face Transformers:

```bash
cd ~
PYTHONPATH=~/tools/virtualenv python3 -m virtualenv ~/venvs/qwen36-transformers
source ~/venvs/qwen36-transformers/bin/activate

python -m pip install --upgrade pip uv
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
uv pip install "transformers[serving]" accelerate pillow sentencepiece protobuf requests
```

Check:

```bash
python - <<'PY'
import torch, transformers
print("torch:", torch.__version__)
print("torch cuda:", torch.version.cuda)
print("transformers:", transformers.__version__)
PY
```

### 7. Controlled model download

The first attempt to download directly from `transformers serve` had stalled. So we
downloaded the model first, from the login node, without occupying a GPU.

With the venv active:

```bash
source ~/venvs/qwen36-transformers/bin/activate
export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub
python -m pip install -U "huggingface_hub[cli]"
```

Download:

```bash
hf download Qwen/Qwen3.6-27B \
  --local-dir ~/hf_cache/models--Qwen--Qwen3.6-27B-local \
  --max-workers 4
```

The complete download created:

```text
/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local
```

Observed downloaded size:

```text
55.6GB
```

### 8. Start the Qwen 3.6 27B server

Inside a long GPU job:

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

On the GPU node:

```bash
source ~/venvs/qwen36-transformers/bin/activate
export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

transformers serve ~/hf_cache/models--Qwen--Qwen3.6-27B-local \
  --port 8000 \
  --continuous-batching
```

Good output:

```text
Application startup complete.
Uvicorn running on http://localhost:8000
```

Note: the Transformers server listens on the GPU node's `localhost`, so to reach it from
the Mac an SSH tunnel via jump host is needed.

### 9. Tunnel from the Mac to the GPU node

If the GPU node is `gnode14`, from the Mac:

```bash
ssh -J g.dambrosio65@studenti.unisa.it@lnode.hpc.unisa.it \
  -L 8000:127.0.0.1:8000 \
  g.dambrosio65@studenti.unisa.it@gnode14
```

If local port `8000` is already occupied:

```bash
ssh -J g.dambrosio65@studenti.unisa.it@lnode.hpc.unisa.it \
  -L 8001:127.0.0.1:8000 \
  g.dambrosio65@studenti.unisa.it@gnode14
```

### 10. Test from the Mac

List models:

```bash
curl http://localhost:8000/v1/models
```

Chat request:

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local",
    "messages": [
      {"role": "user", "content": "Write exactly these three words and nothing else: Qwen up and running"}
    ],
    "max_tokens": 120
  }'
```

Important note: when the server is started from a local path, the request `model` must use
the local path:

```text
/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local
```

It is not enough to use:

```text
Qwen/Qwen3.6-27B
```

### 11. MASS configuration

In the MASS project the configuration was created:

```text
configs/models_local_qwen36_27b_hpc.yaml
```

The config uses:

```yaml
provider: openai_compatible
model: /home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local
api_key_env: LOCAL_QWEN_API_KEY
base_url: http://localhost:8000/v1
```

In the MASS project's `.env` file the following was added:

```bash
LOCAL_QWEN_API_KEY=dummy
```

## Usage

This section describes what to do every time you want to reuse Qwen 3.6 27B with MASS,
starting from when you have already SSH'd into the computing center.

### 1. Check that you are on the login node

```bash
hostname
```

Expected output: `lnode01`, `lnode02`, or similar.

### 2. Check whether you have active jobs

```bash
squeue -u "$USER"
```

If you see an old job you want to stop:

```bash
scancel JOBID
```

Replace `JOBID` with the number in the first column.

### 3. Request an A100 with SLURM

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

If it stays idle, you are in the queue. From a second terminal you can check:

```bash
squeue -u "$USER"
```

When it starts, the prompt changes to `gnode...`.

### 4. Note the GPU node name

Inside the job:

```bash
hostname
```

Example:

```text
gnode14
```

This name is needed for the tunnel from the Mac.

### 5. Start Qwen 3.6 27B on the GPU node

Still inside the GPU node:

```bash
source ~/venvs/qwen36-transformers/bin/activate
export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

transformers serve ~/hf_cache/models--Qwen--Qwen3.6-27B-local \
  --port 8000 \
  --continuous-batching
```

Leave this terminal open. The model stays active as long as:

- the terminal stays open;
- the SLURM job stays active;
- you do not press `Ctrl+C`;
- the job's time limit does not expire.

### 6. Open the tunnel from the Mac

In a new terminal on the Mac, replacing `gnode14` with the node obtained from `hostname`:

```bash
ssh -J g.dambrosio65@studenti.unisa.it@lnode.hpc.unisa.it \
  -L 8000:127.0.0.1:8000 \
  g.dambrosio65@studenti.unisa.it@gnode09
```

Leave this terminal open too.

If you get:

```text
bind [127.0.0.1]:8000: Address already in use
```

use local port 8001:

```bash
ssh -J g.dambrosio65@studenti.unisa.it@lnode.hpc.unisa.it \
  -L 8001:127.0.0.1:8000 \
  g.dambrosio65@studenti.unisa.it@gnode14
```

In that case MASS will also have to use `http://localhost:8001/v1` instead of
`http://localhost:8000/v1`.

### 7. Quick test from the Mac

If you use port 8000:

```bash
curl http://localhost:8000/v1/models
```

If you use port 8001:

```bash
curl http://localhost:8001/v1/models
```

If it returns JSON and you see the model, the tunnel works.

### 8. Start MASS

In the MASS project, make sure `.env` contains:

```bash
LOCAL_QWEN_API_KEY=dummy
```

Then use the config:

```text
configs/models_local_qwen36_27b_hpc.yaml
```

From the Streamlit interface, select that config in the models menu.

From the CLI:

```bash
python -m app.main \
  --models-config configs/models_local_qwen36_27b_hpc.yaml \
  --task "Build a CLI TODO app with tests"
```

### 9. What must stay open

To use MASS with Qwen 3.6 27B the following must stay active:

1. FortiClient VPN.
2. The SLURM job on the GPU node.
3. The terminal with `transformers serve`.
4. The terminal with the SSH tunnel.
5. MASS on the Mac.

If any of these drops, MASS can no longer reach the model.

### 10. How to stop everything

1. Stop MASS if you are using it.
2. In the SSH tunnel terminal press:

   ```text
   Ctrl+C
   ```

   or:

   ```bash
   exit
   ```

3. In the `transformers serve` server terminal press:

   ```text
   Ctrl+C
   ```

4. Exit the GPU job:

   ```bash
   exit
   ```

5. Check that no jobs remain:

   ```bash
   squeue -u "$USER"
   ```

6. If you need to cancel a leftover job:

   ```bash
   scancel JOBID
   ```

### 11. Common problems

#### Local port occupied

Error:

```text
Address already in use
```

Solution: use `8001` in the tunnel and change `base_url` in MASS to:

```text
http://localhost:8001/v1
```

#### The server says the requested model does not match

Similar error:

```text
Server is pinned to '/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local'
```

Solution: always use as model:

```text
/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.6-27B-local
```

#### Qwen produces a lot of reasoning

Qwen 3.6 tends to reason before the answer. With the local Transformers server we were not
able to disable thinking through the OpenAI-compatible API. For this reason the MASS config
was given long timeouts and fairly large output tokens.

#### The job expires

When the SLURM time expires, the server shuts down. You have to repeat the procedure from
the "Usage" section, starting from the `srun` request.
