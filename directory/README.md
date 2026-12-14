# Open medical datasets on Hugging Face, mapped

11,478 datasets, read from the Hub on 2026-12-14. Made by `scripts/build_directory.py` with the logic of [repomapper](https://github.com/cryptoAGI/repomapper).

**Listed does not mean checked.** The licence is what each author states. The category is guessed from the name and topics. drAIML answers from only [two of these datasets](../docs/INGEST.md#datasets-that-can-answer).

Search them in the app under **Models and datasets**, which also asks the Hub what changed since this day.

| Category | Group | Datasets |
|---|---|---:|
| [Mental health and psychology](#mental-health-and-psychology) | Conditions | 261 |
| [Physiotherapy, movement and sport](#physiotherapy-movement-and-sport) | Conditions | 41 |
| [Teeth, eyes and skin](#teeth-eyes-and-skin) | Pictures and signals | 183 |
| [Cells and tissue](#cells-and-tissue) | Pictures and signals | 111 |
| [Scans and X-rays](#scans-and-x-rays) | Pictures and signals | 498 |
| [Surgery and endoscopy](#surgery-and-endoscopy) | Pictures and signals | 30 |
| [Heart, brain and body signals](#heart-brain-and-body-signals) | Pictures and signals | 115 |
| [Speech and sound](#speech-and-sound) | Pictures and signals | 120 |
| [Cancer](#cancer) | Conditions | 128 |
| [Medicines and chemistry](#medicines-and-chemistry) | Medicines and biology | 574 |
| [Genes, proteins and biology](#genes-proteins-and-biology) | Medicines and biology | 89 |
| [Infections and vaccines](#infections-and-vaccines) | Conditions | 42 |
| [Diabetes, heart disease and long-term conditions](#diabetes-heart-disease-and-long-term-conditions) | Conditions | 98 |
| [Women, birth and children](#women-birth-and-children) | Conditions | 33 |
| [Research papers and trials](#research-papers-and-trials) | Text | 320 |
| [Patient notes and records](#patient-notes-and-records) | Text | 167 |
| [Doctor and patient conversations](#doctor-and-patient-conversations) | Text | 240 |
| [Exams, questions and tests of models](#exams-questions-and-tests-of-models) | Text | 874 |
| [Reasoning and training text](#reasoning-and-training-text) | Text | 621 |
| [Hospitals, staff and care](#hospitals-staff-and-care) | Public health | 88 |
| [Food, farming and environment](#food-farming-and-environment) | Public health | 299 |
| [Health statistics by country](#health-statistics-by-country) | Public health | 4,816 |
| [Predicting illness from tables](#predicting-illness-from-tables) | Other | 824 |
| Not sorted |  | 906 |

**Copies:** 574 datasets say in their first commit that they were duplicated from another. Most copied: [qiaojin/PubMedQA](https://huggingface.co/datasets/qiaojin/PubMedQA) (13), [nisten/opus5-5-doctor-patient-conversations-all-human-diseases](https://huggingface.co/datasets/nisten/opus5-5-doctor-patient-conversations-all-human-diseases) (13), [kyegorov/mcd_rppg](https://huggingface.co/datasets/kyegorov/mcd_rppg) (11), [FreedomIntelligence/medical-o1-reasoning-SFT](https://huggingface.co/datasets/FreedomIntelligence/medical-o1-reasoning-SFT) (11), [OpenMed/Medical-Reasoning-SFT-GPT-OSS-120B](https://huggingface.co/datasets/OpenMed/Medical-Reasoning-SFT-GPT-OSS-120B) (10). A copy made another way is not recognised.

**Last update, 2026-12-14 to 2026-12-14:** 0 datasets new, 60 changed, 0 no longer fit, 0 gone or renamed. Their names are in [changes.json](changes.json).

**[Every dataset, by category and publisher](datasets/README.md)**

The most liked of each category, copies left out:

## Mental health and psychology

- [heliosbrahma/mental_health_chatbot_dataset](https://huggingface.co/datasets/heliosbrahma/mental_health_chatbot_dataset): mit, text-generation, 95 likes, changed 2024-02-29
- [hysong/MentalBench](https://huggingface.co/datasets/hysong/MentalBench): cc-by-4.0, question-answering, 40 likes, changed 2026-08-04
- [boltuix/emotions-dataset](https://huggingface.co/datasets/boltuix/emotions-dataset): mit, 38 likes, changed 2025-05-25
- [Falah/Alzheimer_MRI](https://huggingface.co/datasets/Falah/Alzheimer_MRI): apache-2.0, image-classification, 34 likes, changed 2023-07-04
- [vibhorag101/phr_mental_therapy_dataset](https://huggingface.co/datasets/vibhorag101/phr_mental_therapy_dataset): mit, text-generation, 28 likes, changed 2023-12-03
- [fadodr/mental_health_therapy](https://huggingface.co/datasets/fadodr/mental_health_therapy): mit, 17 likes, changed 2024-08-02
- [ZahrizhalAli/mental_health_conversational_dataset](https://huggingface.co/datasets/ZahrizhalAli/mental_health_conversational_dataset): mit, text-generation, 15 likes, changed 2023-08-25
- [BAAI/IndustryCorpus2_medicine_health_psychology_traditional_chinese_medicine](https://huggingface.co/datasets/BAAI/IndustryCorpus2_medicine_health_psychology_traditional_chinese_medicine): apache-2.0, 14 likes, changed 2026-08-19

## Physiotherapy, movement and sport

- [cdoswald/SPIDER](https://huggingface.co/datasets/cdoswald/SPIDER): cc-by-4.0, image-segmentation, 25 likes, changed 2025-01-12
- [rajpurkarlab/3DReasonKnee](https://huggingface.co/datasets/rajpurkarlab/3DReasonKnee): cc-by-4.0, 11 likes, changed 2026-05-10
- [BoneHub/visible-human-3d-models](https://huggingface.co/datasets/BoneHub/visible-human-3d-models): cc-by-4.0, image-segmentation, 10 likes, changed 2026-11-06
- [serhanayberkkilic/physiotherapy-evidence-qa](https://huggingface.co/datasets/serhanayberkkilic/physiotherapy-evidence-qa): cc-by-4.0, question-answering, 4 likes, changed 2025-11-22
- [RafaelJaime/calisthenics_exercises](https://huggingface.co/datasets/RafaelJaime/calisthenics_exercises): cc0-1.0, 4 likes, changed 2025-01-09
- [HazSylvia/Fitness_Unformatted](https://huggingface.co/datasets/HazSylvia/Fitness_Unformatted): mit, text-generation, 3 likes, changed 2024-02-25
- [MHkhan50/roman-urdu-physio-soap-notes](https://huggingface.co/datasets/MHkhan50/roman-urdu-physio-soap-notes): cc-by-4.0, summarization, 2 likes, changed 2026-11-27
- [AVS-Net/knee_fast_mri](https://huggingface.co/datasets/AVS-Net/knee_fast_mri): afl-3.0, 1 likes, changed 2023-08-25

## Teeth, eyes and skin

- [zirak-ai/COde](https://huggingface.co/datasets/zirak-ai/COde): cc-by-4.0, image-classification, 21 likes, changed 2026-12-04
- [Mreeb/Dermatology-Question-Answer-Dataset-For-Fine-Tuning](https://huggingface.co/datasets/Mreeb/Dermatology-Question-Answer-Dataset-For-Fine-Tuning): apache-2.0, text-generation, 7 likes, changed 2023-11-11
- [RichardChenZH/Med-Banana-80K](https://huggingface.co/datasets/RichardChenZH/Med-Banana-80K): cc-by-4.0, image-to-image, 6 likes, changed 2026-06-01
- [kingabzpro/dermatology-qa-firecrawl-dataset](https://huggingface.co/datasets/kingabzpro/dermatology-qa-firecrawl-dataset): apache-2.0, question-answering, 5 likes, changed 2025-08-12
- [Lines/Open-Domain-Oral-Disease-QA-Dataset](https://huggingface.co/datasets/Lines/Open-Domain-Oral-Disease-QA-Dataset): mit, 5 likes, changed 2024-04-28
- [smartretina2025/paired_retina](https://huggingface.co/datasets/smartretina2025/paired_retina): mit, 4 likes, changed 2025-03-25
- [shivvamm/skin_disease](https://huggingface.co/datasets/shivvamm/skin_disease): mit, 4 likes, changed 2024-10-05
- [ctmedtech/DDR-dataset](https://huggingface.co/datasets/ctmedtech/DDR-dataset): cc-by-4.0, image-segmentation, 3 likes, changed 2025-10-31

## Cells and tissue

- [minhanhto09/NuCLS_dataset](https://huggingface.co/datasets/minhanhto09/NuCLS_dataset): cc0-1.0, 26 likes, changed 2024-07-13
- [yatin-superintelligence/blood-pathology-lims-environment](https://huggingface.co/datasets/yatin-superintelligence/blood-pathology-lims-environment): cc-by-4.0, text-generation, 19 likes, changed 2026-07-09
- [timm/plant-pathology-2021](https://huggingface.co/datasets/timm/plant-pathology-2021): apache-2.0, image-classification, 12 likes, changed 2026-09-24
- [Jiabang/Single-cell_Microscopy_Images_for_Cancer_Classification](https://huggingface.co/datasets/Jiabang/Single-cell_Microscopy_Images_for_Cancer_Classification): cc-by-4.0, image-classification, 11 likes, changed 2026-11-05
- [lingshu-medical-mllm/lingshu_training_data_medical_domain](https://huggingface.co/datasets/lingshu-medical-mllm/lingshu_training_data_medical_domain): mit, image-to-text, 10 likes, changed 2026-08-31
- [owkin/plism-dataset-tiles](https://huggingface.co/datasets/owkin/plism-dataset-tiles): cc-by-4.0, image-feature-extraction, 9 likes, changed 2025-03-03
- [Dearcat/CPathPatchFeature](https://huggingface.co/datasets/Dearcat/CPathPatchFeature): apache-2.0, image-feature-extraction, 8 likes, changed 2025-10-30
- [seq-to-pheno/TCGA-Cancer-Variant-and-Clinical-Data](https://huggingface.co/datasets/seq-to-pheno/TCGA-Cancer-Variant-and-Clinical-Data): mit, table-to-text, 5 likes, changed 2024-10-07

## Scans and X-rays

- [flaviagiammarino/vqa-rad](https://huggingface.co/datasets/flaviagiammarino/vqa-rad): cc0-1.0, visual-question-answering, 106 likes, changed 2023-06-03
- [flaviagiammarino/path-vqa](https://huggingface.co/datasets/flaviagiammarino/path-vqa): mit, visual-question-answering, 77 likes, changed 2023-06-03
- [eltorio/ROCO-radiology](https://huggingface.co/datasets/eltorio/ROCO-radiology): mit, 31 likes, changed 2024-11-07
- [codepawl/ct-anatomy-glb](https://huggingface.co/datasets/codepawl/ct-anatomy-glb): cc-by-4.0, 17 likes, changed 2026-11-14
- [BearSubj13/CoronaryDominance](https://huggingface.co/datasets/BearSubj13/CoronaryDominance): cc0-1.0, video-classification, 16 likes, changed 2026-10-29
- [jatinnabhoya/Radiology_Report_RAG-data](https://huggingface.co/datasets/jatinnabhoya/Radiology_Report_RAG-data): mit, 14 likes, changed 2026-12-10
- [albertvillanova/medmnist-v2](https://huggingface.co/datasets/albertvillanova/medmnist-v2): cc-by-4.0, image-classification, 13 likes, changed 2023-05-30
- [rohithbojja/medical-vqa](https://huggingface.co/datasets/rohithbojja/medical-vqa): mit, 12 likes, changed 2024-04-27

## Surgery and endoscopy

- [jchen396/SutureBot](https://huggingface.co/datasets/jchen396/SutureBot): cc-by-4.0, 11 likes, changed 2025-10-23
- [aleperez24/SurgLaVi](https://huggingface.co/datasets/aleperez24/SurgLaVi): cc-by-sa-4.0, zero-shot-classification, 6 likes, changed 2026-03-03
- [ai4colonoscopy/ColonINST-v1](https://huggingface.co/datasets/ai4colonoscopy/ColonINST-v1): apache-2.0, question-answering, 6 likes, changed 2025-02-04
- [nct-tso/lasana](https://huggingface.co/datasets/nct-tso/lasana): cc-by-4.0, video-classification, 4 likes, changed 2026-04-20
- [devpatel1012/Surgical-Vision-Question-Answer-dataset](https://huggingface.co/datasets/devpatel1012/Surgical-Vision-Question-Answer-dataset): apache-2.0, visual-question-answering, 4 likes, changed 2026-11-16
- [sbonilla/imed](https://huggingface.co/datasets/sbonilla/imed): cc-by-4.0, depth-estimation, 3 likes, changed 2026-11-05
- [ardamamur/EgoExOR](https://huggingface.co/datasets/ardamamur/EgoExOR): apache-2.0, 3 likes, changed 2026-06-01
- [joonhaim/surgical-tool-recognition-full-multiview](https://huggingface.co/datasets/joonhaim/surgical-tool-recognition-full-multiview): mit, object-detection, 1 likes, changed 2026-04-04

## Heart, brain and body signals

- [LANSG/ECG-Grounding](https://huggingface.co/datasets/LANSG/ECG-Grounding): apache-2.0, image-text-to-text, 9 likes, changed 2025-12-11
- [Ahus-AIM/Open-ECG-Digitizer-Development-Dataset](https://huggingface.co/datasets/Ahus-AIM/Open-ECG-Digitizer-Development-Dataset): apache-2.0, 8 likes, changed 2026-01-16
- [NeuroTec/SWEC_iEEG_Dataset](https://huggingface.co/datasets/NeuroTec/SWEC_iEEG_Dataset): cdla-permissive-2.0, 5 likes, changed 2025-08-16
- [JayF14/chb-mit-preprocessed-eeg](https://huggingface.co/datasets/JayF14/chb-mit-preprocessed-eeg): odc-by, tabular-classification, 5 likes, changed 2026-11-23
- [deepsynthbody/deepfake-ecg-small](https://huggingface.co/datasets/deepsynthbody/deepfake-ecg-small): cc-by-4.0, 4 likes, changed 2024-06-13
- [PKUDigitalHealth/ECG-Protocol-Guided-Grounding-CoT](https://huggingface.co/datasets/PKUDigitalHealth/ECG-Protocol-Guided-Grounding-CoT): apache-2.0, image-text-to-text, 4 likes, changed 2026-02-09
- [ekacare/spandan-1M-V1.0-raw](https://huggingface.co/datasets/ekacare/spandan-1M-V1.0-raw): cc-by-sa-4.0, 3 likes, changed 2025-03-16
- [Jwoo5/ECG-Reasoning-Benchmark](https://huggingface.co/datasets/Jwoo5/ECG-Reasoning-Benchmark): odbl, image-text-to-text, 3 likes, changed 2026-11-18

## Speech and sound

- [ekacare/eka-medical-asr-evaluation-dataset](https://huggingface.co/datasets/ekacare/eka-medical-asr-evaluation-dataset): mit, automatic-speech-recognition, 59 likes, changed 2025-07-30
- [leduckhai/MultiMed](https://huggingface.co/datasets/leduckhai/MultiMed): mit, automatic-speech-recognition, 28 likes, changed 2026-12-11
- [leduckhai/VietMed](https://huggingface.co/datasets/leduckhai/VietMed): mit, automatic-speech-recognition, 28 likes, changed 2026-12-11
- [cloud0day3/alania-domain-text-tr](https://huggingface.co/datasets/cloud0day3/alania-domain-text-tr): cc-by-4.0, text-to-speech, 19 likes, changed 2026-12-12
- [tensorxt/ViMedCSS](https://huggingface.co/datasets/tensorxt/ViMedCSS): cc-by-4.0, automatic-speech-recognition, 17 likes, changed 2026-02-20
- [Hani89/medical_asr_recording_dataset](https://huggingface.co/datasets/Hani89/medical_asr_recording_dataset): apache-2.0, automatic-speech-recognition, 11 likes, changed 2023-10-10
- [HeshamHaroon/Dahee7](https://huggingface.co/datasets/HeshamHaroon/Dahee7): apache-2.0, automatic-speech-recognition, 7 likes, changed 2024-02-06
- [BeTraC/betrac-2026](https://huggingface.co/datasets/BeTraC/betrac-2026): cc-by-4.0, automatic-speech-recognition, 6 likes, changed 2026-11-11

## Cancer

- [mnemoraorg/wisconsin-breast-cancer-diagnostic](https://huggingface.co/datasets/mnemoraorg/wisconsin-breast-cancer-diagnostic): ecl-2.0, tabular-classification, 11 likes, changed 2025-08-11
- [microsoft/CancerGUIDE](https://huggingface.co/datasets/microsoft/CancerGUIDE): mit, 8 likes, changed 2026-02-06
- [scikit-learn/breast-cancer-wisconsin](https://huggingface.co/datasets/scikit-learn/breast-cancer-wisconsin): cc-by-sa-4.0, 7 likes, changed 2022-06-20
- [lablab-ai-amd-developer-hackathon/OncoAgent-Clinical-266K](https://huggingface.co/datasets/lablab-ai-amd-developer-hackathon/OncoAgent-Clinical-266K): apache-2.0, text-generation, 7 likes, changed 2026-05-09
- [tahoebio/Tahoe-x1-embeddings](https://huggingface.co/datasets/tahoebio/Tahoe-x1-embeddings): apache-2.0, feature-extraction, 6 likes, changed 2025-12-03
- [tarekmasryo/cancer-risk-factors-data](https://huggingface.co/datasets/tarekmasryo/cancer-risk-factors-data): cc-by-4.0, tabular-classification, 5 likes, changed 2026-02-09
- [owkin/nct-crc-he](https://huggingface.co/datasets/owkin/nct-crc-he): cc-by-sa-3.0, image-classification, 4 likes, changed 2023-10-26
- [AnodeAI/Synthetic-cancer-clinical-genomics](https://huggingface.co/datasets/AnodeAI/Synthetic-cancer-clinical-genomics): cc-by-4.0, tabular-classification, 3 likes, changed 2026-05-16

## Medicines and chemistry

- [MMMU/MMMU](https://huggingface.co/datasets/MMMU/MMMU): apache-2.0, question-answering, 344 likes, changed 2026-10-05
- [MMMU/MMMU_Pro](https://huggingface.co/datasets/MMMU/MMMU_Pro): apache-2.0, question-answering, 106 likes, changed 2026-10-05
- [CohereLabs/include-base-44](https://huggingface.co/datasets/CohereLabs/include-base-44): apache-2.0, multiple-choice, 53 likes, changed 2025-04-15
- [saheedniyi/naijaweb](https://huggingface.co/datasets/saheedniyi/naijaweb): mit, text-generation, 39 likes, changed 2024-10-23
- [FreedomIntelligence/CMB](https://huggingface.co/datasets/FreedomIntelligence/CMB): apache-2.0, question-answering, 38 likes, changed 2024-04-05
- [Mxode/I_Wonder_Why-Chinese](https://huggingface.co/datasets/Mxode/I_Wonder_Why-Chinese): cc-by-sa-4.0, text-generation, 26 likes, changed 2025-05-12
- [PetraAI/PetraAI](https://huggingface.co/datasets/PetraAI/PetraAI): apache-2.0, text-classification, 24 likes, changed 2023-09-14
- [Locutusque/hercules-v2.0](https://huggingface.co/datasets/Locutusque/hercules-v2.0): apache-2.0, 24 likes, changed 2024-02-07

## Genes, proteins and biology

- [U4R/DocGenome](https://huggingface.co/datasets/U4R/DocGenome): cc-by-4.0, question-answering, 19 likes, changed 2024-12-18
- [tsynbio/ProteinLMBench](https://huggingface.co/datasets/tsynbio/ProteinLMBench): apache-2.0, question-answering, 19 likes, changed 2024-05-23
- [katielink/genomic-benchmarks](https://huggingface.co/datasets/katielink/genomic-benchmarks): apache-2.0, 7 likes, changed 2023-08-25
- [jojo-ai-mst/Burmese-Microbiology-1K](https://huggingface.co/datasets/jojo-ai-mst/Burmese-Microbiology-1K): cc-by-sa-4.0, text-generation, 5 likes, changed 2024-07-25
- [farrell236/NSCLC-Radiomics-NIFTI](https://huggingface.co/datasets/farrell236/NSCLC-Radiomics-NIFTI): cc-by-3.0, 4 likes, changed 2025-01-17
- [xuejun72/HR-VILAGE-3K3M](https://huggingface.co/datasets/xuejun72/HR-VILAGE-3K3M): cc-by-4.0, zero-shot-classification, 3 likes, changed 2026-08-30
- [hiyata/Virus-Host-Genomes](https://huggingface.co/datasets/hiyata/Virus-Host-Genomes): mit, text-classification, 3 likes, changed 2026-04-05
- [hugging-science/jain-clinical-antibody-polyreactivity](https://huggingface.co/datasets/hugging-science/jain-clinical-antibody-polyreactivity): mit, text-classification, 3 likes, changed 2025-12-17

## Infections and vaccines

- [sc890/DEEPFRUlT_DATASET](https://huggingface.co/datasets/sc890/DEEPFRUlT_DATASET): apache-2.0, feature-extraction, 46 likes, changed 2024-03-11
- [moukaii/Tuberculosis_Dataset](https://huggingface.co/datasets/moukaii/Tuberculosis_Dataset): apache-2.0, feature-extraction, 21 likes, changed 2024-03-02
- [EmanuelN/ncdc_lassa_fever_timeseries](https://huggingface.co/datasets/EmanuelN/ncdc_lassa_fever_timeseries): cc-by-4.0, 6 likes, changed 2025-12-02
- [Qdrant/ColBERT-TREC-COVID](https://huggingface.co/datasets/Qdrant/ColBERT-TREC-COVID): mit, feature-extraction, 2 likes, changed 2024-02-16
- [jamesjiadazhan/NHANES](https://huggingface.co/datasets/jamesjiadazhan/NHANES): cc0-1.0, tabular-classification, 1 likes, changed 2026-11-13
- [jojo-ai-mst/Myanmar-Tuberculosis-Guidelines-Instructions](https://huggingface.co/datasets/jojo-ai-mst/Myanmar-Tuberculosis-Guidelines-Instructions): mit, question-answering, 1 likes, changed 2026-04-25
- [SidneyBissoli/sipni-dicionarios](https://huggingface.co/datasets/SidneyBissoli/sipni-dicionarios): cc-by-4.0, tabular-classification, 1 likes, changed 2026-03-07
- [group10/environmental-drivers-respiratory-disease-sri-lanka](https://huggingface.co/datasets/group10/environmental-drivers-respiratory-disease-sri-lanka): cc-by-4.0, tabular-regression, 1 likes, changed 2026-09-14

## Diabetes, heart disease and long-term conditions

- [marianeft/diabetes_prediction_dataset](https://huggingface.co/datasets/marianeft/diabetes_prediction_dataset): apache-2.0, text-classification, 9 likes, changed 2025-03-04
- [BTX24/tekno21-brain-stroke-dataset-multi](https://huggingface.co/datasets/BTX24/tekno21-brain-stroke-dataset-multi): apache-2.0, image-classification, 7 likes, changed 2025-03-18
- [BTX24/tekno21-brain-stroke-dataset-binary](https://huggingface.co/datasets/BTX24/tekno21-brain-stroke-dataset-binary): apache-2.0, image-classification, 6 likes, changed 2025-03-16
- [MaxPrestige/Synthetic-Diabetes-Dataset](https://huggingface.co/datasets/MaxPrestige/Synthetic-Diabetes-Dataset): mit, token-classification, 4 likes, changed 2025-11-24
- [nezahatkorkmaz/heart-disease-dataset](https://huggingface.co/datasets/nezahatkorkmaz/heart-disease-dataset): mit, 3 likes, changed 2025-03-24
- [WaltonFuture/Diabetica-SFT](https://huggingface.co/datasets/WaltonFuture/Diabetica-SFT): mit, question-answering, 3 likes, changed 2025-03-14
- [HPAI-BSC/HEART](https://huggingface.co/datasets/HPAI-BSC/HEART): cc-by-4.0, visual-question-answering, 2 likes, changed 2026-07-08
- [WaltonFuture/Diabetica-o1-SFT](https://huggingface.co/datasets/WaltonFuture/Diabetica-o1-SFT): mit, question-answering, 2 likes, changed 2025-03-14

## Women, birth and children

- [GianlucaMondillo/Pediatric_medical_reasoning](https://huggingface.co/datasets/GianlucaMondillo/Pediatric_medical_reasoning): apache-2.0, question-answering, 3 likes, changed 2025-05-08
- [SimPPL/sakhi](https://huggingface.co/datasets/SimPPL/sakhi): cc-by-4.0, question-answering, 2 likes, changed 2026-05-07
- [YuYuanzi/pregnancy_all](https://huggingface.co/datasets/YuYuanzi/pregnancy_all): apache-2.0, question-answering, 1 likes, changed 2026-04-08
- [tuc111/mhgen-maternal-health-convos](https://huggingface.co/datasets/tuc111/mhgen-maternal-health-convos): mit, text-generation, 1 likes, changed 2025-07-30
- [yensonalvi6/ginecologia-venezuela](https://huggingface.co/datasets/yensonalvi6/ginecologia-venezuela): mit, text-generation, 1 likes, changed 2025-06-20
- [SidneyBissoli/sinasc](https://huggingface.co/datasets/SidneyBissoli/sinasc): cc-by-4.0, tabular-classification, 0 likes, changed 2026-08-18
- [agency-fund/gshealth-armman](https://huggingface.co/datasets/agency-fund/gshealth-armman): cc-by-4.0, 0 likes, changed 2026-11-24
- [codesentineldata/materna-atlas-maternal-fetal-health-atlas](https://huggingface.co/datasets/codesentineldata/materna-atlas-maternal-fetal-health-atlas): cc-by-4.0, 0 likes, changed 2026-11-29

## Research papers and trials

- [qiaojin/PubMedQA](https://huggingface.co/datasets/qiaojin/PubMedQA): mit, question-answering, 348 likes, changed 2024-03-06
- [FreedomIntelligence/PubMedVision](https://huggingface.co/datasets/FreedomIntelligence/PubMedVision): apache-2.0, question-answering, 107 likes, changed 2025-02-18
- [bigbio/pubmed_qa](https://huggingface.co/datasets/bigbio/pubmed_qa): mit, 61 likes, changed 2024-03-23
- [rag-datasets/rag-mini-bioasq](https://huggingface.co/datasets/rag-datasets/rag-mini-bioasq): cc-by-2.5, question-answering, 43 likes, changed 2024-06-17
- [louisbrulenaudet/clinical-trials](https://huggingface.co/datasets/louisbrulenaudet/clinical-trials): apache-2.0, question-answering, 42 likes, changed 2025-06-19
- [owaiskha9654/PubMed_MultiLabel_Text_Classification_Dataset_MeSH](https://huggingface.co/datasets/owaiskha9654/PubMed_MultiLabel_Text_Classification_Dataset_MeSH): afl-3.0, text-classification, 27 likes, changed 2023-01-30
- [laion/Scientific-Summaries](https://huggingface.co/datasets/laion/Scientific-Summaries): cc-by-4.0, summarization, 25 likes, changed 2026-11-13
- [fedml/PubMedQA_instruction](https://huggingface.co/datasets/fedml/PubMedQA_instruction): mit, question-answering, 23 likes, changed 2023-09-27

## Patient notes and records

- [AGBonnet/augmented-clinical-notes](https://huggingface.co/datasets/AGBonnet/augmented-clinical-notes): mit, text-generation, 77 likes, changed 2024-01-24
- [ncbi/Open-Patients](https://huggingface.co/datasets/ncbi/Open-Patients): cc-by-sa-4.0, 29 likes, changed 2025-05-11
- [NHSEDataScience/synthetic_clinical_notes](https://huggingface.co/datasets/NHSEDataScience/synthetic_clinical_notes): mit, 19 likes, changed 2026-06-29
- [awacke1/ICD10-Clinical-Terminology](https://huggingface.co/datasets/awacke1/ICD10-Clinical-Terminology): mit, 19 likes, changed 2024-01-31
- [richardyoung/synthea-575k-patients](https://huggingface.co/datasets/richardyoung/synthea-575k-patients): mit, text-generation, 14 likes, changed 2026-03-23
- [har1/MTS_Dialogue-Clinical_Note](https://huggingface.co/datasets/har1/MTS_Dialogue-Clinical_Note): mit, feature-extraction, 14 likes, changed 2024-04-01
- [Nigeria-Health-data-OCR-pipeline/African-Medical-Records](https://huggingface.co/datasets/Nigeria-Health-data-OCR-pipeline/African-Medical-Records): cc-by-4.0, image-to-text, 11 likes, changed 2026-07-17
- [Technoculture/synthetic-clinical-notes-embedded](https://huggingface.co/datasets/Technoculture/synthetic-clinical-notes-embedded): mit, question-answering, 11 likes, changed 2024-02-11

## Doctor and patient conversations

- [nisten/opus5-5-doctor-patient-conversations-all-human-diseases](https://huggingface.co/datasets/nisten/opus5-5-doctor-patient-conversations-all-human-diseases): apache-2.0, question-answering, 285 likes, changed 2026-09-27
- [sojuL/RubricHub_v1](https://huggingface.co/datasets/sojuL/RubricHub_v1): apache-2.0, text-generation, 203 likes, changed 2026-02-03
- [ticoAg/Chinese-medical-dialogue](https://huggingface.co/datasets/ticoAg/Chinese-medical-dialogue): apache-2.0, 73 likes, changed 2023-08-18
- [gretelai/symptom_to_diagnosis](https://huggingface.co/datasets/gretelai/symptom_to_diagnosis): apache-2.0, text-classification, 55 likes, changed 2023-05-24
- [tyang816/MedChatZH](https://huggingface.co/datasets/tyang816/MedChatZH): apache-2.0, question-answering, 38 likes, changed 2026-09-02
- [OnDeviceMedNotes/synthetic-medical-conversations-deepseek-v3](https://huggingface.co/datasets/OnDeviceMedNotes/synthetic-medical-conversations-deepseek-v3): mit, 35 likes, changed 2025-01-29
- [erhwenkuo/medical_dialogue-chinese-zhtw](https://huggingface.co/datasets/erhwenkuo/medical_dialogue-chinese-zhtw): mit, text-generation, 25 likes, changed 2023-09-27
- [OpenMed/MedDialog](https://huggingface.co/datasets/OpenMed/MedDialog): apache-2.0, text-generation, 24 likes, changed 2026-03-07

## Exams, questions and tests of models

- [ikala/tmmluplus](https://huggingface.co/datasets/ikala/tmmluplus): mit, question-answering, 196 likes, changed 2026-09-23
- [FreedomIntelligence/huatuo_encyclopedia_qa](https://huggingface.co/datasets/FreedomIntelligence/huatuo_encyclopedia_qa): apache-2.0, text-generation, 94 likes, changed 2023-05-17
- [Malikeh1375/medical-question-answering-datasets](https://huggingface.co/datasets/Malikeh1375/medical-question-answering-datasets): mit, question-answering, 83 likes, changed 2026-04-09
- [TsinghuaC3I/MedXpertQA](https://huggingface.co/datasets/TsinghuaC3I/MedXpertQA): mit, table-question-answering, 68 likes, changed 2025-07-09
- [BoKelvin/SLAKE](https://huggingface.co/datasets/BoKelvin/SLAKE): cc-by-4.0, visual-question-answering, 67 likes, changed 2024-02-28
- [actava/chi-bench](https://huggingface.co/datasets/actava/chi-bench): apache-2.0, text-generation, 63 likes, changed 2026-10-26
- [FreedomIntelligence/huatuo_knowledge_graph_qa](https://huggingface.co/datasets/FreedomIntelligence/huatuo_knowledge_graph_qa): apache-2.0, text-generation, 53 likes, changed 2023-07-07
- [BioMistral/BioInstructQA](https://huggingface.co/datasets/BioMistral/BioInstructQA): apache-2.0, question-answering, 37 likes, changed 2026-12-07

## Reasoning and training text

- [FreedomIntelligence/medical-o1-reasoning-SFT](https://huggingface.co/datasets/FreedomIntelligence/medical-o1-reasoning-SFT): apache-2.0, question-answering, 1,192 likes, changed 2025-04-22
- [shibing624/medical](https://huggingface.co/datasets/shibing624/medical): apache-2.0, text-generation, 446 likes, changed 2024-10-12
- [neginb/OpenMedReason](https://huggingface.co/datasets/neginb/OpenMedReason): cc-by-4.0, visual-question-answering, 333 likes, changed 2026-12-03
- [OpenMed/Medical-Reasoning-SFT-GPT-OSS-120B](https://huggingface.co/datasets/OpenMed/Medical-Reasoning-SFT-GPT-OSS-120B): apache-2.0, text-generation, 246 likes, changed 2025-12-12
- [FreedomIntelligence/medical-o1-verifiable-problem](https://huggingface.co/datasets/FreedomIntelligence/medical-o1-verifiable-problem): apache-2.0, question-answering, 125 likes, changed 2024-12-30
- [SylvanL/Traditional-Chinese-Medicine-Dataset-SFT](https://huggingface.co/datasets/SylvanL/Traditional-Chinese-Medicine-Dataset-SFT): apache-2.0, table-question-answering, 110 likes, changed 2026-08-02
- [gamino/wiki_medical_terms](https://huggingface.co/datasets/gamino/wiki_medical_terms): gpl-3.0, text-classification, 107 likes, changed 2022-12-20
- [OpenMed/Medical-Reasoning-SFT-Mega](https://huggingface.co/datasets/OpenMed/Medical-Reasoning-SFT-Mega): apache-2.0, text-generation, 102 likes, changed 2026-02-06

## Hospitals, staff and care

- [strova-ai/synthetic-healthcare-admissions](https://huggingface.co/datasets/strova-ai/synthetic-healthcare-admissions): apache-2.0, 144 likes, changed 2025-08-26
- [yatin-superintelligence/digital-hospital-environment](https://huggingface.co/datasets/yatin-superintelligence/digital-hospital-environment): cc-by-4.0, text-generation, 16 likes, changed 2026-07-09
- [rahulvyasm/medical_insurance_data](https://huggingface.co/datasets/rahulvyasm/medical_insurance_data): mit, 2 likes, changed 2024-03-26
- [MHkhan50/clinic-task-decomposition](https://huggingface.co/datasets/MHkhan50/clinic-task-decomposition): cc-by-4.0, text-generation, 2 likes, changed 2026-11-28
- [ekrombouts/dutch_nursing_home_notes](https://huggingface.co/datasets/ekrombouts/dutch_nursing_home_notes): cc-by-sa-4.0, text-classification, 2 likes, changed 2024-06-29
- [reactive-labs/clinic-administration](https://huggingface.co/datasets/reactive-labs/clinic-administration): apache-2.0, reinforcement-learning, 1 likes, changed 2026-12-10
- [tarekmasryo/hospital-deterioration-dataset](https://huggingface.co/datasets/tarekmasryo/hospital-deterioration-dataset): cc-by-4.0, tabular-classification, 1 likes, changed 2026-02-08
- [awacke1/NPI-Providers-And-Facilities-By-Taxonomy](https://huggingface.co/datasets/awacke1/NPI-Providers-And-Facilities-By-Taxonomy): mit, 1 likes, changed 2023-01-18

## Food, farming and environment

- [opendatalab/Sci-Base](https://huggingface.co/datasets/opendatalab/Sci-Base): cc-by-4.0, 40 likes, changed 2026-05-27
- [adarshzolekar/foods-nutrition-dataset](https://huggingface.co/datasets/adarshzolekar/foods-nutrition-dataset): cc-by-4.0, tabular-classification, 12 likes, changed 2026-09-08
- [susnato/plant_disease_detection_processed](https://huggingface.co/datasets/susnato/plant_disease_detection_processed): cc-by-4.0, object-detection, 9 likes, changed 2023-11-25
- [DigiGreen/Crop_Disease_Images](https://huggingface.co/datasets/DigiGreen/Crop_Disease_Images): cc-by-4.0, image-classification, 7 likes, changed 2026-07-28
- [hugging-science/awesome-food-allergy-datasets](https://huggingface.co/datasets/hugging-science/awesome-food-allergy-datasets): apache-2.0, 7 likes, changed 2025-10-15
- [ruslan/bioleaflets-biomedical-ner](https://huggingface.co/datasets/ruslan/bioleaflets-biomedical-ner): apache-2.0, text-generation, 5 likes, changed 2023-02-08
- [thomasat/diet-planning](https://huggingface.co/datasets/thomasat/diet-planning): mit, 5 likes, changed 2025-05-13
- [issai/LLM_for_Dietary_Recommendation_System](https://huggingface.co/datasets/issai/LLM_for_Dietary_Recommendation_System): mit, text-generation, 4 likes, changed 2025-02-19

## Health statistics by country

- [electricsheepafrica/africa-synth-aid-flows-medical-multimodal-fracture-all](https://huggingface.co/datasets/electricsheepafrica/africa-synth-aid-flows-medical-multimodal-fracture-all): cc-by-4.0, tabular-classification, 5 likes, changed 2026-08-12
- [electricsheepafrica/africa-synth-diabetes-diabetes-dataset-all](https://huggingface.co/datasets/electricsheepafrica/africa-synth-diabetes-diabetes-dataset-all): cc-by-4.0, tabular-classification, 3 likes, changed 2026-08-12
- [electricsheepafrica/africa-synth-malaria-malaria-burden-spatiotemporal-all](https://huggingface.co/datasets/electricsheepafrica/africa-synth-malaria-malaria-burden-spatiotemporal-all): cc-by-4.0, tabular-classification, 2 likes, changed 2026-08-12
- [electricsheepafrica/africa-synth-tuberculosis-chest-ctscan-african-ehr-all](https://huggingface.co/datasets/electricsheepafrica/africa-synth-tuberculosis-chest-ctscan-african-ehr-all): odbl, image-classification, 1 likes, changed 2026-08-12
- [electricsheepafrica/warehouse-inventory-management](https://huggingface.co/datasets/electricsheepafrica/warehouse-inventory-management): cc-by-4.0, tabular-classification, 1 likes, changed 2026-08-12
- [LeagueLabs/synth-health-guardrails](https://huggingface.co/datasets/LeagueLabs/synth-health-guardrails): cdla-permissive-2.0, text-classification, 1 likes, changed 2026-07-24
- [electricsheepafrica/breast-cancer-africa-adjusted-dataset](https://huggingface.co/datasets/electricsheepafrica/breast-cancer-africa-adjusted-dataset): cc-by-4.0, tabular-classification, 1 likes, changed 2026-08-12
- [electricsheepafrica/blood-bank-supply-management](https://huggingface.co/datasets/electricsheepafrica/blood-bank-supply-management): cc-by-4.0, tabular-classification, 1 likes, changed 2026-08-12

## Predicting illness from tables

- [lvimuth/HealthRisk-1500-Medical-Risk-Prediction](https://huggingface.co/datasets/lvimuth/HealthRisk-1500-Medical-Risk-Prediction): mit, text-classification, 5 likes, changed 2025-02-02
- [pranked03/ViDAS](https://huggingface.co/datasets/pranked03/ViDAS): cc-by-4.0, video-classification, 4 likes, changed 2024-10-25
- [ClarusC64/image-report-consistency-radiology-v01](https://huggingface.co/datasets/ClarusC64/image-report-consistency-radiology-v01): mit, tabular-classification, 2 likes, changed 2026-01-17
- [YDXX/Risk-assessment-datasets](https://huggingface.co/datasets/YDXX/Risk-assessment-datasets): apache-2.0, 1 likes, changed 2026-10-29
- [proteinglm/fold_prediction](https://huggingface.co/datasets/proteinglm/fold_prediction): apache-2.0, text-classification, 1 likes, changed 2024-11-20
- [stripeddonkey-data/nairobi-longitudinal-healthcare-utilization](https://huggingface.co/datasets/stripeddonkey-data/nairobi-longitudinal-healthcare-utilization): cc-by-4.0, tabular-classification, 1 likes, changed 2026-09-19
- [mnemoraorg/calorie-burnt-15k](https://huggingface.co/datasets/mnemoraorg/calorie-burnt-15k): ecl-2.0, tabular-classification, 1 likes, changed 2025-09-24
- [biomap-research/fold_prediction](https://huggingface.co/datasets/biomap-research/fold_prediction): apache-2.0, text-classification, 1 likes, changed 2024-09-22

## Files

- `directory.json.gz`: `fields` names the columns of `datasets` and `models`. `sorted` holds, for each dataset in order, its place in `categories`. `copies` maps a copy to its origin.
- [`datasets/`](datasets/README.md): the same list as pages to read.
- `changes.json`: what the last 20 updates found.
- `meta.json`: counts, and how many were left out and why.
