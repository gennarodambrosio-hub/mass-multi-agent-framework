# 10 — Deploy su HPC con vLLM

Questa sezione spiega come **servire un modello locale** con vLLM su un cluster HPC ed
esporlo a MASS come endpoint OpenAI-compatible. È l'alternativa a OpenRouter quando si
vuole girare un modello open-weight sulla propria GPU (es. per privacy, costi o
controllo).

> La guida operativa **completa e testata** (con i comandi esatti, le versioni delle
> wheel e i troubleshooting incontrati) è nell'appendice
> [`appendice_vllm_setup.md`](appendice_vllm_setup.md). Qui trovi lo schema
> concettuale; per rifare il setup segui quell'appendice passo-passo.
> *(L'appendice contiene riferimenti specifici all'ambiente HPC UNISA — login SSH e
> path del cluster — da adattare al proprio account.)*

## Idea di fondo

```
[ Cluster HPC ]  vLLM serve il modello su una GPU, endpoint OpenAI-compatible :8003
        │
        │  tunnel SSH  (porta remota → porta locale)
        ▼
[ Mac locale ]   MASS parla con http://localhost:8003/v1  come se fosse OpenRouter
```

Poiché vLLM espone un'API **OpenAI-compatible**, MASS lo usa con lo stesso client
(`provider: openai_compatible`): cambia solo `base_url` e `model`.

## Passi essenziali

1. **Connessione al cluster** (VPN + SSH al login node).
2. **Ambiente Python** dedicato (virtualenv) sul cluster.
3. **Installazione di PyTorch CUDA e vLLM** (versioni compatibili con la GPU — vedi la
   guida: es. vLLM `0.20.1` + CUDA 12.9 su A100).
4. **Avvio del server vLLM** in modalità OpenAI-compatible sul modello scelto (es.
   `Qwen/Qwen3.6-27B`), su una porta remota (es. `8003`).
5. **Tunnel SSH** dalla macchina locale verso quella porta, così l'endpoint diventa
   `http://localhost:8003/v1`.

## Config MASS per il modello locale

Serve un file `configs/models_local_*.yaml` che punti all'endpoint locale. Schema:

```yaml
roles:
  coder:
    provider: openai_compatible
    model: Qwen/Qwen3.6-27B            # come esposto dal server vLLM
    api_key_env: OPENROUTER_API_KEY     # una qualsiasi env var non vuota; vLLM non valida la chiave
    base_url: http://localhost:8003/v1
    temperature: 0.0
    max_tokens: 8192
    capabilities:
      supports_json: true               # abilita il JSON mode se il server lo supporta
      supports_tools: false
      max_context: 32768                # allinealo al contesto con cui hai avviato il server
```

Esempi già pronti: `configs/models_local_qwen36_27b_hpc_vllm.yaml` e simili.

## Note importanti

- **Contesto:** `max_context` nella config deve essere ≤ al contesto con cui è stato
  avviato il server vLLM, altrimenti le richieste lunghe falliscono.
- **Parser di tool-calling:** se vuoi il tool-calling agentico con un modello locale,
  il server va avviato con il parser corretto per quel modello (dipende dal modello);
  con il parser sbagliato il tool-calling può fallire silenziosamente.
- **Chiave API:** vLLM di norma non richiede una chiave reale, ma il client MASS
  pretende che l'env var indicata da `api_key_env` esista e sia non vuota: basta un
  valore fittizio.
- **Altri backend:** esistono anche guide storiche per SGLang e per altri modelli
  (MiniMax, Qwen2.5-Coder) tra gli appunti non inclusi nella consegna. Non sono
  coperte qui per scelta: il percorso supportato e consigliato è **vLLM**.
