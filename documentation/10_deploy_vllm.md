# 10 — HPC deployment with vLLM

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/10_deploy_vllm.md)

This section explains how to **serve a local model** with vLLM on an HPC cluster and
expose it to MASS as an OpenAI-compatible endpoint. It is the alternative to OpenRouter
when you want to run an open-weight model on your own GPU (e.g. for privacy, cost, or
control).

> The **complete and tested** operational guide (with the exact commands, wheel versions,
> and troubleshooting encountered) is in the appendix
> [`appendix_vllm_setup.md`](appendix_vllm_setup.md). Here you find the conceptual scheme;
> to redo the setup follow that appendix step by step.
> *(The appendix contains specific references to the UNISA HPC environment — SSH login and
> cluster paths — to be adapted to your own account.)*

## Core idea

```
[ HPC cluster ]  vLLM serves the model on a GPU, OpenAI-compatible endpoint :8003
        │
        │  SSH tunnel  (remote port → local port)
        ▼
[ Local Mac ]    MASS talks to http://localhost:8003/v1  as if it were OpenRouter
```

Because vLLM exposes an **OpenAI-compatible** API, MASS uses it with the same client
(`provider: openai_compatible`): only `base_url` and `model` change.

## Essential steps

1. **Connect to the cluster** (VPN + SSH to the login node).
2. Dedicated **Python environment** (virtualenv) on the cluster.
3. **Install CUDA PyTorch and vLLM** (versions compatible with the GPU — see the guide:
   e.g. vLLM `0.20.1` + CUDA 12.9 on A100).
4. **Start the vLLM server** in OpenAI-compatible mode on the chosen model (e.g.
   `Qwen/Qwen3.6-27B`), on a remote port (e.g. `8003`).
5. **SSH tunnel** from the local machine to that port, so the endpoint becomes
   `http://localhost:8003/v1`.

## MASS config for the local model

You need a `configs/models_local_*.yaml` file that points to the local endpoint. Scheme:

```yaml
roles:
  coder:
    provider: openai_compatible
    model: Qwen/Qwen3.6-27B            # as exposed by the vLLM server
    api_key_env: OPENROUTER_API_KEY     # any non-empty env var; vLLM does not validate the key
    base_url: http://localhost:8003/v1
    temperature: 0.0
    max_tokens: 8192
    capabilities:
      supports_json: true               # enable JSON mode if the server supports it
      supports_tools: false
      max_context: 32768                # align it with the context the server was started with
```

Ready-made examples: `configs/models_local_qwen36_27b_hpc_vllm.yaml` and similar.

## Important notes

- **Context:** `max_context` in the config must be ≤ the context the vLLM server was
  started with, otherwise long requests fail.
- **Tool-calling parser:** if you want agentic tool-calling with a local model, the server
  must be started with the correct parser for that model (it depends on the model); with
  the wrong parser, tool-calling can fail silently.
- **API key:** vLLM usually does not require a real key, but the MASS client requires that
  the env var indicated by `api_key_env` exists and is non-empty: a dummy value is enough.
- **Other backends:** there are also historical guides for SGLang and other models
  (MiniMax, Qwen2.5-Coder) among the notes not included in the delivery. They are not
  covered here by choice: the supported and recommended path is **vLLM**.
