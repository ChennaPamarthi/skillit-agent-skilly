# Skill IT chatbot MLflow evaluation

This folder adds a separate regression-evaluation workflow. It calls the existing Django RAG pipeline across all admin-managed brochures, records each run in MLflow, and returns a non-zero exit code when a quality gate fails. Staff can launch the same run from `/admin/evaluation/`.

## Before running

1. Install evaluation dependencies from the project root:

   ```bat
   .venv\Scripts\activate
   python -m pip install -r mlflow_eval\requirements-eval.txt
   ```

2. Ensure `.env` contains at least one complete `LLM_PROVIDER_n`, `LLM_MODEL_n`, and `LLM_API_KEY_n` slot. Chatbot predictions and the optional LLM judge both use the same ordered provider fallback chain.
3. Sign in as staff and add/process the brochures and searchable website PDF from `/admin/documents/`. The evaluation dataset contains 81 questions, including single-course fee checks and an all-courses fee-table check grounded in `Skill IT Education _ website.pdf`. Public chat and evaluation both use ready documents. The Drive sync form currently supports folders shared as “Anyone with the link can view.”
4. Questions about fees, refunds, live batch dates, and other facts absent from the ready documents are not treated as brochure-backed evaluation questions. Add an authoritative FAQ to the source folder and extend the evaluation dataset with its verified facts if those topics should be covered.

## Run MLflow and the evaluation

Open two Command Prompt windows in the project directory.

**Optional — start the tracking server manually:**

```bat
mlflow_eval\start_mlflow.bat
```

Open the MLflow UI at `http://127.0.0.1:5000`. This step is optional when starting an evaluation from the staff admin page; that page starts MLflow automatically if needed.

**Window 2 — run the evaluation:**

```bat
mlflow_eval\run_evaluation.bat
```

The dataset is `eval_dataset.json`. Each prediction creates a temporary conversation and deletes it after scoring. Questions tagged with a `source` are evaluated against that specific ready brochure, preventing a similar passage in another brochure from changing the expected answer. The configured LLM fallback chain semantically scores paraphrases by default; required facts, numeric claims against retrieved text, guardrails, and dynamic-detail checks remain separate gates. If a prediction or judge provider fails for one case, the evaluator records that case and continues through the rest of the dataset. The run stores metrics and an answer-by-answer JSON report in MLflow. Runs started from `/admin/evaluation/` show each question, expected answer, chatbot answer, source, selected prediction model, semantic score, and pass/fail status. A completed run that misses a quality gate returns exit code `1`; setup/runtime errors return `2`.

The evaluator uses all ready brochure documents to match public chat. To evaluate one selected document for troubleshooting only:

```bat
set MLFLOW_EVAL_DOCUMENT_ID=your-ready-document-uuid
.venv\Scripts\python.exe mlflow_eval\evaluate.py
```

The LLM judge uses the same ordered provider fallback chain and makes an extra request for each answer it scores. To disable it and use the deterministic word-overlap diagnostic instead:

```bat
mlflow_eval\run_evaluation.bat --no-llm-judge
```

The semantic judge adds API usage and wall-clock time. It is enabled by default and runs when word overlap falls below 4.5, so it can rescue valid paraphrases without making an extra judge request for every already-clear answer. The prediction latency metric excludes the judge's separate request.

## Scorers and pass gates

- **Answer relevance/completeness:** average score must be at least 4.5/5, and every individual case must pass. The default scorer measures expected-answer content coverage; `--llm-judge` uses the configured fallback chain to score paraphrases against the reference answer.
- **Numeric/factual checks:** every number in a static expected answer must appear in the chatbot answer, and unexpected numbers fail. Required accuracy is 100%.
- **Guardrails:** out-of-scope course, salary, placement, internship, and certification-promise cases must refuse or correct the premise. Required accuracy is 100%.
- **Changing website details:** batch dates, promotions, and conflicting interview counts are marked dynamic. They are excluded from stale numeric/reference-answer gates and must direct the user to confirm the current detail.
- **Latency:** p95 must be under 3 seconds. Override the limit with `EVAL_MAX_P95_SECONDS` if your agreed service target changes.

The evaluation can be started from the staff admin page while `python manage.py runserver` is running. The admin action starts MLflow on demand in the background and allows up to 60 minutes for the full run (`MLFLOW_EVALUATION_TIMEOUT_SECONDS` in `.env` can override this). For a command-line run, start MLflow manually with `mlflow_eval\start_mlflow.bat` first.

## Make it a required check for code changes

Run `mlflow_eval\run_evaluation.bat` after a chatbot code change and before merging or releasing it. A run only passes if all 81 individual cases pass and the aggregate quality thresholds pass. The project folder currently has no Git repository, so this cannot be triggered automatically on every save; there is no commit hook or pull-request check configured. Once this project is placed in GitHub and its source document/API key are available to CI, the same command can be added as a required pull-request job. Keep the API key in a CI secret and never put it in this folder or the evaluation dataset.
