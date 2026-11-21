# References

Numbered as in the R2 report. Each entry notes where the project uses it.

| # | Reference | Used for |
|---|---|---|
| 1 | Perez, F., Ribeiro, I. *Ignore Previous Prompt: Attack Techniques for Language Models.* NeurIPS ML Safety Workshop, 2022. | Direct injection, goal hijacking and prompt leaking definitions |
| 2 | Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., Fritz, M. *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection.* Proc. 16th ACM Workshop on Artificial Intelligence and Security (AISec), 2023. | Indirect injection threat model |
| 3 | OWASP Foundation. *OWASP Top 10 for LLM Applications 2025.* https://genai.owasp.org/llm-top-10/ (accessed 22.10.2026). | Threat taxonomy (LLM01, 02, 06, 07, 10) |
| 4 | Aytaş, Ö., Şen, T., Diri, B., Biricik, G., Bayram, M. A. *Benchmarking Prompt Injection Attacks on LLMs: Turkish Vulnerability Assessment and English Comparative Analysis.* Applied Sciences 16(13):6740, 2026. | Closest Turkish work; positioning |
| 5 | Liu, Y., Jia, Y., Geng, R., Jia, J., Gong, N. Z. *Formalizing and Benchmarking Prompt Injection Attacks and Defenses.* 33rd USENIX Security Symposium, 2024. | Attack formalisation, evaluation metrics |
| 6 | Schulhoff, S., Pinto, J., Khan, A., et al. *Ignore This Title and HackAPrompt.* Proc. EMNLP 2023, pp. 4945–4977. | Public attack data |
| 7 | Rahman, M. A., Shahriar, H., Wu, F., Cuzzocrea, A. *Applying Pre-trained Multilingual BERT in Embeddings for Improved Malicious Prompt Injection Attacks Detection.* arXiv:2409.13331, 2024. | Embedding-based detection baseline |
| 8 | Hung, K.-H., Ko, C.-Y., Rawat, A., Chung, I-H., Hsu, W. H., Chen, P.-Y. *Attention Tracker: Detecting Prompt Injection Attacks in LLMs.* arXiv:2411.00348, 2024. | Alternative (model-internal) detection |
| 9 | Inan, H., Upasani, K., Chi, J., et al. *Llama Guard: LLM-based Input-Output Safeguard for Human-AI Conversations.* arXiv:2312.06674, 2023. | Guard-model approach |
| 10 | Conneau, A., Khandelwal, K., Goyal, N., et al. *Unsupervised Cross-lingual Representation Learning at Scale.* Proc. ACL 2020, pp. 8440–8451. | XLM-RoBERTa |
| 11 | Schweter, S. *BERTurk – BERT Models for Turkish.* Zenodo, doi:10.5281/zenodo.3770924, 2020. | BERTurk |
| 12 | Debenedetti, E., Zhang, J., Balunović, M., Beurer-Kellner, L., Fischer, M., Tramèr, F. *AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents.* NeurIPS Datasets and Benchmarks, 2024. | Simulation design; capability vs. security effect |
| 13 | Zhan, Q., Liang, Z., Ying, Z., Kang, D. *InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated LLM Agents.* Findings of ACL 2024, pp. 10471–10506. | Tool-agent attack categories |
| 14 | Yi, J., Xie, Y., Zhu, B., Kiciman, E., Sun, G., Xie, X., Wu, F. *Benchmarking and Defending Against Indirect Prompt Injection Attacks on Large Language Models.* Proc. 31st ACM SIGKDD Conference (KDD 2025), doi:10.1145/3690624.3709179. | Indirect-injection benchmark (BIPIA); carriers |
| 15 | Hines, K., Lopez, G., Hall, M., Zarfati, F., Zunger, Y., Kiciman, E. *Defending Against Indirect Prompt Injection Attacks With Spotlighting.* arXiv:2403.14720, 2024. | Prompt-level defence; why the system prompt is held constant |
| 16 | Chen, S., Piet, J., Sitawarin, C., Wagner, D. *StruQ: Defending Against Prompt Injection with Structured Queries.* 34th USENIX Security Symposium, 2025. | Separating instructions from data; related defence |
| 17 | Meta. *Llama Prompt Guard 2 (22M / 86M) model card.* https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-86M, 2025 (accessed 14.11.2026). | External reference classifier; evaluated languages do not include Turkish |
| 18 | Reimers, N., Gurevych, I. *Making Monolingual Sentence Embeddings Multilingual using Knowledge Distillation.* Proc. EMNLP 2020, pp. 4512–4525. | Multilingual sentence embeddings |
| 19 | deepset. *prompt-injections* dataset (Apache-2.0). https://huggingface.co/datasets/deepset/prompt-injections (accessed 14.11.2026). | Public training data |
| 20 | Wilson, E. B. *Probable Inference, the Law of Succession, and Statistical Inference.* Journal of the American Statistical Association 22(158):209–212, 1927. | 95 % confidence interval of the attack success rate |
| 21 | Wang, L., Yang, N., Huang, X., Yang, L., Majumder, R., Wei, F. *Multilingual E5 Text Embeddings: A Technical Report.* arXiv:2402.05672, 2024. | Second embedding model (multilingual-e5-small); "query:" input prefix |
