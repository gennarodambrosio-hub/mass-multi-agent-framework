# Setup Qwen 3.8 27B su HPC UNISA con vLLM (Multi-GPU & 7 Ore)

Questa guida descrive la procedura di setup per servire `Qwen/Qwen3.8-27B` su GPU NVIDIA A100 (80GB) del cluster HPC UNISA tramite vLLM in background (SLURM batch), con supporto per 7 ore e parallelizzazione multi-GPU.

## Specifiche del Setup

- **Modello:** `Qwen/Qwen3.8-27B`
- **Path locale cluster:** `/home/G.DAMBROSIO65/hf_cache/models--Qwen--Qwen3.8-27B-local`
- **Backend:** vLLM `0.20.1` con PyTorch `2.11.0+cu129`
- **Partizione SLURM:** `gpuq` (NVIDIA A100-SXM4 80GB)
- **Account:** `did_tesi_nlp_330`
- **Tempo limite:** `07:00:00` (7 ore)
- **Contesto (`max-model-len`):** `131072` (128k token)
- **Tool-calling parser:** `qwen3_coder` con `--enable-auto-tool-choice`
- **Reasoning parser:** `qwen3`

---

## 1. Script SLURM Batch con Porta Dinamica

Sul login node del cluster (`lnode01` o `lnode02`):

```bash
mkdir -p ~/mass_vllm_logs

cat > ~/run_vllm_qwen38_7h.sbatch <<'EOF'
#!/usr/bin/env bash
#SBATCH --job-name=mass-qwen38
#SBATCH --partition=gpuq
#SBATCH -A did_tesi_nlp_330
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus-per-task=1
#SBATCH --time=07:00:00
#SBATCH --output=/home/G.DAMBROSIO65/mass_vllm_logs/vllm-%j.out
#SBATCH --error=/home/G.DAMBROSIO65/mass_vllm_logs/vllm-%j.err

set -euo pipefail

PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("", 0)); print(s.getsockname()[1]); s.close()')

echo "JOB_ID: $SLURM_JOB_ID | NODE: $(hostname) | PORT: $PORT" >> ~/mass_vllm_endpoints.txt

source ~/venvs/vllm-qwen36-cu129/bin/activate

export HF_HOME=~/hf_cache
export HUGGINGFACE_HUB_CACHE=~/hf_cache/hub

vllm serve ~/hf_cache/models--Qwen--Qwen3.8-27B-local   --host 0.0.0.0   --port "$PORT"   --dtype bfloat16   --max-model-len 131072   --gpu-memory-utilization 0.90   --reasoning-parser qwen3   --enable-auto-tool-choice   --tool-call-parser qwen3_coder   --language-model-only
EOF
```

---

## 2. Avvio dei Job (Singolo o Multi-GPU)

Per lanciare 4 GPU A100 in parallelo:

```bash
rm -f ~/mass_vllm_endpoints.txt
for i in {1..4}; do sbatch ~/run_vllm_qwen38_7h.sbatch; done
```

Controlla gli endpoint generati:

```bash
cat ~/mass_vllm_endpoints.txt
```

---

## 3. Apertura Tunnel SSH dal Mac

```bash
ssh   -L 8001:<NODE1>:<PORT1>   -L 8002:<NODE2>:<PORT2>   -L 8003:<NODE3>:<PORT3>   -L 8004:<NODE4>:<PORT4>   -l g.dambrosio65@studenti.unisa.it   lnode.hpc.unisa.it
```

---

## 4. Configurazioni MASS

I file di configurazione in `mass/configs/` pronti all'uso sono:
- `configs/models_local_qwen38_27b_gpu1.yaml` (`http://localhost:8001/v1`)
- `configs/models_local_qwen38_27b_gpu2.yaml` (`http://localhost:8002/v1`)
- `configs/models_local_qwen38_27b_gpu3.yaml` (`http://localhost:8003/v1`)
- `configs/models_local_qwen38_27b_gpu4.yaml` (`http://localhost:8004/v1`)
