from __future__ import annotations
import json
from pathlib import Path
from typing import Any

def find_projecteval_root(preferred: str | Path | None = None) -> Path:
    candidates: list[Path] = []
    if preferred:
        candidates.append(Path(preferred))
    candidates.extend([
        Path("external/ProjectEval"),
        Path("../external/ProjectEval"),
        Path.cwd() / "external" / "ProjectEval",
        Path.cwd().parent / "external" / "ProjectEval",
        Path("/Users/gennaro/Desktop/CarrieraUniversitaria/MultiAgentSystem_laurea_magistrale/external/ProjectEval"),
        Path("/Users/gennaro/Desktop/u/MASS_improved/external/ProjectEval"),
    ])
    for cand in candidates:
        if (cand / "data" / "project_eval_project.json").exists():
            return cand
    return Path(preferred or "external/ProjectEval")

def load_projecteval_projects(projecteval_root: str | Path = 'external/ProjectEval') -> list[dict[str, Any]]:
    resolved_root = find_projecteval_root(projecteval_root)
    dataset_path = resolved_root / 'data' / 'project_eval_project.json'
    if not dataset_path.exists():
        raise FileNotFoundError(f"ProjectEval dataset not found at {dataset_path}")
    raw = json.loads(dataset_path.read_text(encoding='utf-8'))
    projects: list[dict[str, Any]] = []
    for item in raw:
        stack = item['framework_technical_stack'][0]['technical_stack']
        projects.append({'project_id': str(item['project_id']), 'project_type': item['project_type'], 'technical_stack': stack, 'prompt': item.get('nl_prompt', '')})
    return sorted(projects, key=lambda item: int(item['project_id']))