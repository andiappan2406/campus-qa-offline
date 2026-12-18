# PS7 Model and Technique Card

| Item | Implementation |
| --- | --- |
| Answer model | Qwen2.5-1.5B-Instruct in GGUF format. The deployment image uses the Q4 K M quantization. |
| Embedding model | BAAI/bge-small-en-v1.5 via FastEmbed. FAISS indexes normalized vectors for cosine search. |
| Retrieval | BM25, dense retrieval, reciprocal rank fusion, and a check for requested terms and qualifiers. |
| Inference configuration | The model receives the question and numbered evidence sentences. It returns an index that selects cited source text. The application does not display model-generated prose. |
| Structured answers | The application formats SQLite records and calculates attendance comparisons from recorded class counts and the cited policy threshold. |
| Placement | Deterministic ranking with 60% skills, 25% GPA, and 15% attendance, with recorded cutoffs and skill gaps shown separately. |
| Data | Repository sample records and documents, optionally extended with approved local records, text PDFs, and verified historical answers. Neither model is fine-tuned on user data. |
| Resource configuration | One API worker, one serialized GGUF model, 2,048 context tokens, four inference threads, and Docker limits of 5 GiB for the API and 2 GiB for the UI. |

The retrieval check favors direct evidence, so paraphrases outside its institutional vocabulary can be declined. Citations for SQL aggregates identify the result projection and the underlying tables. The confidence field is a retrieval or rule score and has no probabilistic calibration. Scanned PDFs need OCR before ingestion. In the native sample demo with the Q8_0 model, the backend peaked at 2.79 GiB RSS and the Next.js process peaked at 0.14 GiB RSS. These process peaks exclude the browser, OS, and Docker overhead. Docker runtime memory and official benchmark scores require separate measurement.

[Qwen model and license](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF)
