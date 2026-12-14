# Open medical models and datasets

70 models and 61 datasets, checked against Hugging Face on 2026-12-13. A model is listed only if it and every base model it names have an open licence. Licences are as each repository states them.

**Listed does not mean safe.** drAIML has not tested these models on medical questions, and answers from only [two of these datasets](INGEST.md#datasets-that-can-answer). Its answers come from [its own corpus](../README.md#where-answers-come-from).

The app's **Models and datasets** page also searches the full directory: 10,001 models and 11,478 datasets when this was written. For datasets, the page also asks Hugging Face what was added or changed since.

_Written by `scripts/make_lists.py`. Edit `scripts/catalogue.yaml` instead of this file._

## Datasets

| Kind | Repository | Licence | What it is |
|---|---|---|---|
| Corpus | [AGBonnet/augmented-clinical-notes](https://huggingface.co/datasets/AGBonnet/augmented-clinical-notes) | mit | Clinical notes extended with AI-written dialogue |
| Corpus | [awinml/pubmed_case_reports](https://huggingface.co/datasets/awinml/pubmed_case_reports) | cc-by-4.0 | Case reports |
| Corpus | [BAAI/IndustryCorpus_medicine](https://huggingface.co/datasets/BAAI/IndustryCorpus_medicine) | apache-2.0 | Medical text filtered from a web crawl (EN/ZH) |
| Corpus | [FreedomIntelligence/ApolloCorpus](https://huggingface.co/datasets/FreedomIntelligence/ApolloCorpus) | apache-2.0 | Multilingual medical corpus |
| Corpus | [FreedomIntelligence/huatuo_encyclopedia_qa](https://huggingface.co/datasets/FreedomIntelligence/huatuo_encyclopedia_qa) | apache-2.0 | Medical encyclopaedia Q&A (ZH) |
| Corpus | [HiTZ/Multilingual-Medical-Corpus](https://huggingface.co/datasets/HiTZ/Multilingual-Medical-Corpus) | apache-2.0 | EN/ES/FR/IT medical text |
| Corpus | [Medilora/us_medical_license_exam_textbooks_en](https://huggingface.co/datasets/Medilora/us_medical_license_exam_textbooks_en) | mit | Textbook text. The card says MIT; check who owns the books before you reuse it |
| Corpus | [ncbi/Open-Patients](https://huggingface.co/datasets/ncbi/Open-Patients) | cc-by-sa-4.0 | Patient descriptions from public sources, by NCBI |
| Corpus | [NHSEDataScience/synthetic_clinical_notes](https://huggingface.co/datasets/NHSEDataScience/synthetic_clinical_notes) | mit | Synthetic notes; no real patients |
| Corpus | [NLP-FBK/medical-wikipedia-english](https://huggingface.co/datasets/NLP-FBK/medical-wikipedia-english) | cc-by-sa-4.0 | Wikipedia's medical articles |
| Corpus | [openmed-community/TheBlueScrubs-v1-fixed](https://huggingface.co/datasets/openmed-community/TheBlueScrubs-v1-fixed) | apache-2.0 | Medical text filtered from a web crawl |
| Corpus | [slinusc/PubMedAbstractsSubset](https://huggingface.co/datasets/slinusc/PubMedAbstractsSubset) | cc0-1.0 | PubMed abstracts. Publishers may hold rights in abstracts |
| Corpus | [somewheresystems/dataclysm-pubmed](https://huggingface.co/datasets/somewheresystems/dataclysm-pubmed) | apache-2.0 | PubMed titles and abstracts. Publishers may hold rights in abstracts |
| Guidelines | [chisomrutherford/nigeria-clinical-guidelines-dataset](https://huggingface.co/datasets/chisomrutherford/nigeria-clinical-guidelines-dataset) | cc-by-4.0 | Nigerian clinical guidelines |
| Trials | [louisbrulenaudet/clinical-trials](https://huggingface.co/datasets/louisbrulenaudet/clinical-trials) | apache-2.0 | ClinicalTrials.gov records |
| Trials | [Nason/clinicaltrials-database](https://huggingface.co/datasets/Nason/clinicaltrials-database) | cc0-1.0 | ClinicalTrials.gov records |
| Trials | [TrialPanorama/TrialPanorama-database](https://huggingface.co/datasets/TrialPanorama/TrialPanorama-database) | apache-2.0 | Trials linked to their publications |
| Medicines | [everycure/drug-list](https://huggingface.co/datasets/everycure/drug-list) | cc-by-4.0 | Medicines list for drug-repurposing work, by Every Cure |
| Medicines | [Oduwo/drug_label_approved_openfda](https://huggingface.co/datasets/Oduwo/drug_label_approved_openfda) | apache-2.0 | Instruction-style text generated from openFDA labels |
| Retrieval test | [R2MED/PMC-Clinical](https://huggingface.co/datasets/R2MED/PMC-Clinical) | cc-by-4.0 | Finding the right article for a clinical question |
| Retrieval test | [rag-datasets/rag-mini-bioasq](https://huggingface.co/datasets/rag-datasets/rag-mini-bioasq) | cc-by-2.5 | Biomedical questions with their source passages |
| Image QA | [FreedomIntelligence/PubMedVision](https://huggingface.co/datasets/FreedomIntelligence/PubMedVision) | apache-2.0 |  |
| Image QA | [neginb/OpenMedReason](https://huggingface.co/datasets/neginb/OpenMedReason) | cc-by-4.0 | Biomedical images with step-by-step reasoning |
| Reasoning | [FreedomIntelligence/medical-o1-reasoning-SFT](https://huggingface.co/datasets/FreedomIntelligence/medical-o1-reasoning-SFT) | apache-2.0 | Verifiable medical problems with reasoning chains |
| Reasoning | [FreedomIntelligence/medical-o1-verifiable-problem](https://huggingface.co/datasets/FreedomIntelligence/medical-o1-verifiable-problem) | apache-2.0 |  |
| Reasoning | [lingshu-medical-mllm/ReasonMed](https://huggingface.co/datasets/lingshu-medical-mllm/ReasonMed) | apache-2.0 | 370k examples written by AI models |
| Reasoning | [OpenMed/Medical-Reasoning-SFT-Mega](https://huggingface.co/datasets/OpenMed/Medical-Reasoning-SFT-Mega) | apache-2.0 | Written by AI models |
| Reasoning | [UCSC-VLAA/MedReason](https://huggingface.co/datasets/UCSC-VLAA/MedReason) | apache-2.0 | Knowledge-graph-grounded medical reasoning |
| QA collection | [BioMistral/BioInstructQA](https://huggingface.co/datasets/BioMistral/BioInstructQA) | apache-2.0 |  |
| QA collection | [Malikeh1375/medical-question-answering-datasets](https://huggingface.co/datasets/Malikeh1375/medical-question-answering-datasets) | mit |  |
| Symptoms | [gretelai/symptom_to_diagnosis](https://huggingface.co/datasets/gretelai/symptom_to_diagnosis) | apache-2.0 | Symptom descriptions with a diagnosis |
| Safety eval | [openai/healthbench](https://huggingface.co/datasets/openai/healthbench) | mit | Physician-written rubric conversations |
| Safety eval | [openai/healthbench-professional](https://huggingface.co/datasets/openai/healthbench-professional) | mit |  |
| Exam QA | [cais/mmlu](https://huggingface.co/datasets/cais/mmlu) | mit | Includes clinical knowledge, anatomy, medical genetics, professional medicine |
| Exam QA | [FreedomIntelligence/CMB](https://huggingface.co/datasets/FreedomIntelligence/CMB) | apache-2.0 | Chinese medical exams |
| Exam QA | [GBaker/MedQA-USMLE-4-options](https://huggingface.co/datasets/GBaker/MedQA-USMLE-4-options) | cc-by-4.0 | USMLE-style clinical vignettes |
| Exam QA | [HPAI-BSC/CareQA](https://huggingface.co/datasets/HPAI-BSC/CareQA) | apache-2.0 | Spanish healthcare exams (EN/ES) |
| Exam QA | [openlifescienceai/medmcqa](https://huggingface.co/datasets/openlifescienceai/medmcqa) | apache-2.0 | 194k medical entrance-exam MCQs with explanations |
| Exam QA | [super-dainiu/MedicalAgentsBench](https://huggingface.co/datasets/super-dainiu/MedicalAgentsBench) | mit | Hard questions gathered for testing agents |
| Exam QA | [TsinghuaC3I/MedXpertQA](https://huggingface.co/datasets/TsinghuaC3I/MedXpertQA) | mit | Specialist-level questions, with images |
| Rare diseases | [chenxz/RareBench](https://huggingface.co/datasets/chenxz/RareBench) | apache-2.0 |  |
| Radiology VQA | [BoKelvin/SLAKE](https://huggingface.co/datasets/BoKelvin/SLAKE) | cc-by-4.0 | EN/ZH |
| Radiology VQA | [flaviagiammarino/vqa-rad](https://huggingface.co/datasets/flaviagiammarino/vqa-rad) | cc0-1.0 |  |
| Radiology captions | [eltorio/ROCO-radiology](https://huggingface.co/datasets/eltorio/ROCO-radiology) | mit |  |
| Speech | [ekacare/eka-medical-asr-evaluation-dataset](https://huggingface.co/datasets/ekacare/eka-medical-asr-evaluation-dataset) | mit | Indian medical speech |
| Speech | [leduckhai/MultiMed](https://huggingface.co/datasets/leduckhai/MultiMed) | mit | Medical speech in five languages |
| Research QA | [bigbio/pubmed_qa](https://huggingface.co/datasets/bigbio/pubmed_qa) | mit |  |
| Research QA | [qiaojin/PubMedQA](https://huggingface.co/datasets/qiaojin/PubMedQA) | mit | Yes/no/maybe questions answered from PubMed abstracts |
| Dialogue | [FreedomIntelligence/HuatuoGPT-sft-data-v1](https://huggingface.co/datasets/FreedomIntelligence/HuatuoGPT-sft-data-v1) | apache-2.0 |  |
| Clinical cases | [BI55/MedText](https://huggingface.co/datasets/BI55/MedText) | cc-by-4.0 | Patient presentations with assessments |
| Pathology VQA | [flaviagiammarino/path-vqa](https://huggingface.co/datasets/flaviagiammarino/path-vqa) | mit |  |
| Glossary | [gamino/wiki_medical_terms](https://huggingface.co/datasets/gamino/wiki_medical_terms) | gpl-3.0 | Wikipedia medical terms (GPL-3.0) |
| Physiotherapy | [serhanayberkkilic/physiotherapy-evidence-qa](https://huggingface.co/datasets/serhanayberkkilic/physiotherapy-evidence-qa) | cc-by-4.0 | Physiotherapy questions answered from systematic reviews and meta-analyses (EN/TR) |
| Rehabilitation | [Atereoyin/MSK-Medical-Rehabilitation-Dialogue-Assessment](https://huggingface.co/datasets/Atereoyin/MSK-Medical-Rehabilitation-Dialogue-Assessment) | mit | Musculoskeletal and neuro rehabilitation assessments with consultation dialogues |
| Sports & fitness | [hammamwahab/fitness-qa](https://huggingface.co/datasets/hammamwahab/fitness-qa) | apache-2.0 | Fitness, training and exercise-physiology Q&A |
| Exercise library | [Martjn/calisthenics_exercises](https://huggingface.co/datasets/Martjn/calisthenics_exercises) | apache-2.0 | Bodyweight exercises with muscles worked and step-by-step progressions |
| Exercise library | [RafaelJaime/calisthenics_exercises](https://huggingface.co/datasets/RafaelJaime/calisthenics_exercises) | cc0-1.0 | Calisthenics movements by muscle group and equipment |
| Orthopaedics | [Eathan/Orthopedic_QA](https://huggingface.co/datasets/Eathan/Orthopedic_QA) | apache-2.0 | Orthopaedic patient questions and answers |
| Sports injury | [maazsajid/sports-disc-injury-prediction](https://huggingface.co/datasets/maazsajid/sports-disc-injury-prediction) | cc0-1.0 | Sports spinal-disc injury risk data (tabular) |
| Sports recovery | [sarveshchhetri/athlete-recovery-and-biometric-performance-dataset](https://huggingface.co/datasets/sarveshchhetri/athlete-recovery-and-biometric-performance-dataset) | apache-2.0 | Athlete recovery and biometric performance (tabular) |
| Rehabilitation sensors | [Zenodo-ML/TeleRehaB-DSS-Vestibular-Rehabilitation-Wearable-Sensor-Recordings](https://huggingface.co/datasets/Zenodo-ML/TeleRehaB-DSS-Vestibular-Rehabilitation-Wearable-Sensor-Recordings) | cc-by-4.0 | Vestibular rehabilitation wearable recordings |

## Models

| Kind | Repository | Licence | What it is |
|---|---|---|---|
| Engine | [deepseek-ai/DeepSeek-R1-0528](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528) | mit | MIT reasoning model; careful differentials |
| Engine | [deepseek-ai/DeepSeek-V3.1](https://huggingface.co/deepseek-ai/DeepSeek-V3.1) | mit | MIT-licensed frontier MoE |
| Engine | [openai/gpt-oss-120b](https://huggingface.co/openai/gpt-oss-120b) | apache-2.0 | Strong open reasoning model; good default for consultation |
| Engine | [openai/gpt-oss-20b](https://huggingface.co/openai/gpt-oss-20b) | apache-2.0 | Fast, inexpensive open reasoning model |
| Engine | [Qwen/Qwen3-235B-A22B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-235B-A22B-Instruct-2507) | apache-2.0 | Large open MoE, excellent medical knowledge |
| Engine | [Qwen/Qwen3-235B-A22B-Thinking-2507](https://huggingface.co/Qwen/Qwen3-235B-A22B-Thinking-2507) | apache-2.0 | Thinking variant — shows its reasoning |
| Engine | [Qwen/Qwen3-32B](https://huggingface.co/Qwen/Qwen3-32B) | apache-2.0 | Dense 32B; solid all-rounder |
| Engine | [Qwen/Qwen3-Next-80B-A3B-Instruct](https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct) | apache-2.0 | Efficient long-context MoE |
| Engine | [zai-org/GLM-4.6](https://huggingface.co/zai-org/GLM-4.6) | mit | MIT-licensed MoE |
| Vision engine | [Qwen/Qwen3-VL-235B-A22B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-235B-A22B-Instruct) | apache-2.0 | Hosted vision-language model for images (open) |
| Specialist | [baichuan-inc/Baichuan-M2-32B](https://huggingface.co/baichuan-inc/Baichuan-M2-32B) | apache-2.0 | Clinical reasoning. Verifier-trained medical model on Qwen2.5-32B |
| Specialist | [BioMistral/BioMistral-7B](https://huggingface.co/BioMistral/BioMistral-7B) | apache-2.0 | Biomedical qa. Mistral further pre-trained on PubMed Central |
| Specialist | [dousery/medical-reasoning-gpt-oss-20b](https://huggingface.co/dousery/medical-reasoning-gpt-oss-20b) | apache-2.0 | Clinical reasoning. gpt-oss-20b fine-tune |
| Specialist | [EPFLiGHT/Apertus-8B-MeditronFO](https://huggingface.co/EPFLiGHT/Apertus-8B-MeditronFO) | apache-2.0 | Guideline-grounded medicine |
| Specialist | [EPFLiGHT/EuroLLM-9B-MeditronFO](https://huggingface.co/EPFLiGHT/EuroLLM-9B-MeditronFO) | apache-2.0 | Multilingual eu medicine |
| Specialist | [EPFLiGHT/OLMo-2-32B-MeditronFO](https://huggingface.co/EPFLiGHT/OLMo-2-32B-MeditronFO) | apache-2.0 | Guideline-grounded medicine. Fully open base (OLMo) |
| Specialist | [EpistemeAI2/Reasoning-Medical-27B](https://huggingface.co/EpistemeAI2/Reasoning-Medical-27B) | apache-2.0 | Clinical reasoning |
| Specialist | [fastino/Fastino-Nemotron-3.5-Lightning-Healthcare](https://huggingface.co/fastino/Fastino-Nemotron-3.5-Lightning-Healthcare) | apache-2.0 | Healthcare text |
| Specialist | [FreedomIntelligence/HuatuoGPT-3-8B](https://huggingface.co/FreedomIntelligence/HuatuoGPT-3-8B) | apache-2.0 | Medical dialogue |
| Specialist | [FreedomIntelligence/HuatuoGPT-o1-7B](https://huggingface.co/FreedomIntelligence/HuatuoGPT-o1-7B) | apache-2.0 | Medical o1-style reasoning. Think-then-answer, EN/ZH |
| Specialist | [HiTZ/Medical-mT5-large](https://huggingface.co/HiTZ/Medical-mT5-large) | apache-2.0 | Multilingual medical text (en/es/fr/it) |
| Specialist | [Intelligent-Internet/II-Medical-32B-Preview](https://huggingface.co/Intelligent-Internet/II-Medical-32B-Preview) | apache-2.0 | Clinical reasoning |
| Specialist | [Intelligent-Internet/II-Medical-8B](https://huggingface.co/Intelligent-Internet/II-Medical-8B) | apache-2.0 | Clinical reasoning. Qwen3-8B medical reasoning fine-tune |
| Specialist | [Intelligent-Internet/II-Medical-8B-1706](https://huggingface.co/Intelligent-Internet/II-Medical-8B-1706) | apache-2.0 | Clinical reasoning. Later II-Medical revision |
| Specialist | [microsoft/BioGPT-Large](https://huggingface.co/microsoft/BioGPT-Large) | mit | Biomedical text generation |
| Specialist | [microsoft/MediPhi-Clinical](https://huggingface.co/microsoft/MediPhi-Clinical) | mit | Clinical notes |
| Specialist | [microsoft/MediPhi-Guidelines](https://huggingface.co/microsoft/MediPhi-Guidelines) | mit | Clinical guidelines |
| Specialist | [microsoft/MediPhi-Instruct](https://huggingface.co/microsoft/MediPhi-Instruct) | mit | Clinical nlp. Phi-3.5-mini medical instruct (MIT) |
| Specialist | [OpenMedZoo/MedGo](https://huggingface.co/OpenMedZoo/MedGo) | apache-2.0 | Medical (zh) |
| Specialist | [qvac/MedPsy-4B](https://huggingface.co/qvac/MedPsy-4B) | apache-2.0 | Medical q&a. Small enough for phones and laptops |
| Specialist | [snuh/hari-q3](https://huggingface.co/snuh/hari-q3) | apache-2.0 | Medical (ko/en) |
| Specialist | [tokyotech-llm/Medical-Qwen3-Swallow-8B](https://huggingface.co/tokyotech-llm/Medical-Qwen3-Swallow-8B) | apache-2.0 | Medical (ja/en) |
| Specialist | [Writer/palmyra-med-20b](https://huggingface.co/Writer/palmyra-med-20b) | apache-2.0 | Medical text |
| Vision | [General-Medical-AI/UniMedVL](https://huggingface.co/General-Medical-AI/UniMedVL) | apache-2.0 | Medical image understanding and generation |
| Vision | [lingshu-medical-mllm/Lingshu-32B](https://huggingface.co/lingshu-medical-mllm/Lingshu-32B) | mit | Radiology · pathology · dermatology |
| Vision | [lingshu-medical-mllm/Lingshu-7B](https://huggingface.co/lingshu-medical-mllm/Lingshu-7B) | mit | Radiology · pathology · dermatology. Medical multimodal (MIT) |
| Vision | [MBZUAI/MedMO-8B-Next](https://huggingface.co/MBZUAI/MedMO-8B-Next) | apache-2.0 | Medical multimodal |
| Vision | [microsoft/llava-med-v1.5-mistral-7b](https://huggingface.co/microsoft/llava-med-v1.5-mistral-7b) | apache-2.0 | Biomedical image qa |
| Vision | [OpenMed/Qwen3.5-2B-MedVL](https://huggingface.co/OpenMed/Qwen3.5-2B-MedVL) | apache-2.0 | Medical visual qa. Small |
| Vision | [UCSC-VLAA/MedVLThinker-7B-RL_m23k](https://huggingface.co/UCSC-VLAA/MedVLThinker-7B-RL_m23k) | apache-2.0 | Medical visual reasoning |
| Vision | [UII-AI/uAI-NEXUS-MedVLM-1.0a-7B-RL](https://huggingface.co/UII-AI/uAI-NEXUS-MedVLM-1.0a-7B-RL) | apache-2.0 | Medical video |
| Vision | [ZJU-AI4H/Hulu-Med-14B](https://huggingface.co/ZJU-AI4H/Hulu-Med-14B) | apache-2.0 | Medical text · image · video |
| Vision | [ZJU-AI4H/Hulu-Med-32B](https://huggingface.co/ZJU-AI4H/Hulu-Med-32B) | apache-2.0 | Medical text · image · video |
| Vision | [ZJU-AI4H/Hulu-Med-4B](https://huggingface.co/ZJU-AI4H/Hulu-Med-4B) | apache-2.0 | Medical text · image · video |
| Vision | [ZJU-AI4H/Hulu-Med-7B](https://huggingface.co/ZJU-AI4H/Hulu-Med-7B) | apache-2.0 | Medical text · image · video |
| Vision | [ZJU-AI4H/Hulu-Med-Flash-Preview-27B](https://huggingface.co/ZJU-AI4H/Hulu-Med-Flash-Preview-27B) | apache-2.0 | Medical text · image · video |
| Embedding | [abhinand/MedEmbed-base-v0.1](https://huggingface.co/abhinand/MedEmbed-base-v0.1) | apache-2.0 | Medical retrieval embeddings |
| Embedding | [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | mit | Small general embeddings |
| Embedding | [cambridgeltl/SapBERT-from-PubMedBERT-fulltext](https://huggingface.co/cambridgeltl/SapBERT-from-PubMedBERT-fulltext) | apache-2.0 | Links names of the same medical concept |
| Embedding | [kaiko-ai/midnight](https://huggingface.co/kaiko-ai/midnight) | mit | Pathology image features |
| Embedding | [lokeshch19/ModernPubMedBERT](https://huggingface.co/lokeshch19/ModernPubMedBERT) | mit | PubMed sentence embeddings |
| Embedding | [microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224](https://huggingface.co/microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224) | mit | Biomedical images and text in one space |
| Embedding | [NeuML/pubmedbert-base-embeddings](https://huggingface.co/NeuML/pubmedbert-base-embeddings) | apache-2.0 | PubMed sentence embeddings |
| Embedding | [NeuML/pubmedbert-base-embeddings-matryoshka](https://huggingface.co/NeuML/pubmedbert-base-embeddings-matryoshka) | apache-2.0 | PubMed embeddings that can be shortened |
| Encoder | [almanach/camembert-bio-base](https://huggingface.co/almanach/camembert-bio-base) | mit | French |
| Encoder | [emilyalsentzer/Bio_ClinicalBERT](https://huggingface.co/emilyalsentzer/Bio_ClinicalBERT) | mit | Clinical-notes BERT (MIMIC) |
| Encoder | [microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext](https://huggingface.co/microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext) | mit | PubMedBERT base encoder |
| Encoder | [PlanTL-GOB-ES/roberta-base-biomedical-clinical-es](https://huggingface.co/PlanTL-GOB-ES/roberta-base-biomedical-clinical-es) | apache-2.0 | Spanish |
| Encoder | [Simonlee711/Clinical_ModernBERT](https://huggingface.co/Simonlee711/Clinical_ModernBERT) | mit | Clinical text, long context |
| Encoder | [thomas-sounack/BioClinical-ModernBERT-base](https://huggingface.co/thomas-sounack/BioClinical-ModernBERT-base) | mit | Biomedical and clinical text, long context |
| NER | [blaze999/Medical-NER](https://huggingface.co/blaze999/Medical-NER) | mit | Clinical entity recognition |
| NER | [Clinical-AI-Apollo/Medical-NER](https://huggingface.co/Clinical-AI-Apollo/Medical-NER) | mit | Clinical entity recognition |
| NER | [d4data/biomedical-ner-all](https://huggingface.co/d4data/biomedical-ner-all) | apache-2.0 | 107 biomedical entity types |
| NER | [Ihor/gliner-biomed-large-v1.0](https://huggingface.co/Ihor/gliner-biomed-large-v1.0) | apache-2.0 | Finds biomedical entity types you name |
| NER | [OpenMed/OpenMed-NER-PharmaDetect-SuperClinical-434M](https://huggingface.co/OpenMed/OpenMed-NER-PharmaDetect-SuperClinical-434M) | apache-2.0 | Medicine names |
| Deidentify | [obi/deid_roberta_i2b2](https://huggingface.co/obi/deid_roberta_i2b2) | mit | Finds personal details in clinical notes |
| Deidentify | [OpenMed/OpenMed-PII-SuperClinical-Large-434M-v1](https://huggingface.co/OpenMed/OpenMed-PII-SuperClinical-Large-434M-v1) | apache-2.0 | Finds personal details in clinical text |
| Deidentify | [StanfordAIMI/stanford-deidentifier-base](https://huggingface.co/StanfordAIMI/stanford-deidentifier-base) | mit | Finds personal details in radiology reports |
| Speech | [Crystalcareai/Whisper-Medicalv1](https://huggingface.co/Crystalcareai/Whisper-Medicalv1) | mit | Medical speech-to-text |
| Speech | [openai/whisper-large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) | mit | Dictate symptoms (speech-to-text) |
