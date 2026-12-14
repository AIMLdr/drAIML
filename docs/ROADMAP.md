# Roadmap: drAIML 3.1 to 4.0

Version 4 is a consultation with several models, for **clinicians and researchers**. Every model works from the same open sources, every claim is checked
against them, and disagreement is shown. It must also answer, with measurements, whether several models are better than one.

This is a plan, not a promise. Nothing below exists until the [changelog](../CHANGELOG.md) says so.

## Where things stand (2026-12-13)

| Area | Today | Gap |
|---|---|---|
| Several models | **Possible causes** only | Ordinary questions still use one model |
| Tried with | Bonsai, `qwen3:0.6b`, scripted stand-ins. Adding `qwen3:0.6b` did not improve possible causes | No larger model measured |
| Emergency check | Rules caught 9 of the 30 newest emergencies. Bonsai caught 46 of 60 emergencies, but flagged 6 of 20 everyday descriptions. `qwen3:0.6b` caught 22 of the 30 newest, and flagged 6 of 30 everyday messages | Too many missed, and too many false alarms |
| Corpus | 27,407 passages, a third of them drug labels, 1,430 from guidelines | A fitting condition is listed for 37 of 53 held-out descriptions; the bar is 80% |
| Private record | None: a chat ends with the tab | Wallet sign-in exists only for compute donors |
| Ways to run a model | Built: browser, donated compute, local servers, Ollama cloud, Hugging Face, Groq, Mistral, Together, OpenRouter, Anthropic, OpenAI | Most are not yet tried with a real question |

## Rules for every release
- Fixed emergency rules run first, before any model.
- A claim is shown only with a passage that passes `verify.py`. Small models only choose quotations.
- Agreement is a count, never a probability.
- The wallet address and record never go to a model or to drAIML. The person sees any detail before it is sent.
- `ragesearch.py` stays identical to the RAGE standard.
- Test results are published, failures included.

## 3.1: Possible causes, question field, response windows
Built. See the [changelog](../CHANGELOG.md).

## 3.2: every way to run a model, and a way to measure them
Released as 3.2.0 to 3.2.5, with two parts still open: measuring a larger model, and checking the licences of open test sets such as HealthBench.

**Providers** (`engines.py`, `state.py`, `serve.py`, `views/consult.py`)

| Route | How |
|---|---|
| This browser | Bonsai, as now |
| This computer | Ollama, llama.cpp, vLLM, LM Studio; find models automatically, with a setup check that names the fix |
| Ollama cloud | Through the person's own signed-in Ollama, or a loopback-only relay in `serve.py` for people running drAIML locally. **No relay on our server**, because it would see health questions |
| Hugging Face | Sign-in or token, as now |
| API keys | Groq, Mistral, Together, plus OpenRouter, Anthropic and OpenAI |
| drAIML.dmind | Labelled not private; never receives record details |

- Give each provider one capability entry: where data goes, size class, cost, limits. This replaces the hard-coded `SMALL`.
- Closed models are allowed with a person's own key, labelled "not open", and never the default.
- Remove the unused `second_on` and `model2`.

**Measuring** (extend `tests/answer_set.py` into `tests/evaluate.py`)
- Compare search alone, each single model, and panels on the same questions.
- Sets: the 48 answers, emergencies, at least 100 new symptom descriptions, and a sample from open sets such as HealthBench and RareBench after checking their licences.
- Keep a held-out part that is never used for tuning.
- Record model, provider, date, cost and raw output. Paid runs have a spending cap.

## 3.3: multi-model consultation
3.3.1 brought Admin, Anthropic, the clinician view, the larger corpus and a personal library. The consultation below is not built yet.
New `app/draiml/council.py`, with `panel.py` becoming its "possible causes" case. Up to four models and two rounds.

1. **Emergency check:** rules, then the models. Use the 3.2 results to decide which models may raise the alarm.
2. **Missing details:** ask up to three questions, such as age, pregnancy, medicines, allergies and duration.
3. **One shared search:** models may propose search terms, which are run locally. Every model then gets the same numbered passages.
4. **Separate claims:** each model writes short claims with a source, without seeing the others.
5. **Checking in code:** reuse `verify.why_remove`, `attribute` and `quote`.
6. **Cross-examination:** each model sees the surviving claims without names, and marks each as supported, contradicted or not covered, citing a passage.
7. **Assembly in code, not by a model:** agreed, disputed (both sides with sources), raised by one, and not answered by the sources.

**For clinicians:** study type, date and population for each claim, dissent beside the claim, and export as Markdown, JSON and citations (RIS).
**For researchers:** a replay file with prompts, models, corpus hash and outputs, with no wallet address.
**When things fail:** a slow or failed model is named and the rest continue. Estimated cost is shown first.

## 3.4: private record, named by public key
New `record.js` and `app/views/record.py`, using the browser's own encryption. Reuse the donor sign-in's wallet connection, and the HKDF and AES-GCM approach in DeltaVerse's `bankon-vault.js`, but keep this sign-in **separate from the donor login**.

- **Sign in:** one signed message bound to this site. No transaction, no server, no account.
- **Name:** the address is the patient name, shown short with a copy button. No name, birth date or email is asked for.
- **Contents:** past consultations, and optional conditions, medicines, allergies, pregnancy and age band.
- **Encryption:** a random key encrypts the record. That key is locked by the wallet signature and, separately, by a recovery code. Setup signs twice and requires a passphrase if the wallet's signatures differ.
- **Continuing:** on the same browser, sign in. On another, import the encrypted backup file. There is no cloud copy in 4.0.
- **Use:** checked locally against label warnings for allergies, interactions and pregnancy. "Nothing found" is never shown as "safe".
- **Control:** lock, export, delete, and a session with no record.

**Pseudonymous, not anonymous:** a public address can be tied to a person through exchanges, ENS names or past payments. The page says so and recommends a new wallet used for nothing else.

**Test first:** whether wallets work inside the Hugging Face frame, and whether browsers keep storage there. If not, the record opens in its own tab.

## 3.5: larger, better corpus
In `scripts/corpus.py`, `ingest.py`, `licences.py` and `rag.py`:
- **Guidelines first**, then US government patient pages (CDC, NIH institutes), then open full text for reviews, keeping only recommendations and results. Check each source's licence before ingesting. No non-commercial or no-derivatives text.
- **Packs:** a core pack within the current 20 MB limit, and optional specialty packs downloaded on request.
- **Synonyms** from MeSH, so everyday words find clinical ones.
- **Symptom index** built with the corpus instead of at run time in `panel.py`.
- Population, study size and date stored per passage where stated. Retracted articles removed at each build.
- Gaps from 3.2 and from reports decide what is added next.

## 4.0: release
Beta first, with at least two clinicians or researchers trying it. Then 4.0 when all of these hold:

| Gate | Requirement |
|---|---|
| Emergencies | Fixed rules lose none they catch today. On new held-out messages, the panel catches at least 46 of 60 and flags at most 2 of 20 everyday ones |
| Claims | No invented citation, unsupported dose or unsupported cure shown in the evaluation |
| Value | The panel beats the best single model on held-out questions. If not, **one model stays the default** and the result is published |
| Symptoms | A fitting condition is listed for at least 80% of held-out descriptions |
| Privacy | Network capture shows no address or record content leaving the browser without consent |
| Browsers | Tested in Chromium, Firefox, Safari and on a physical phone |

- Without a clinician's review, 4.0 can still ship, but says plainly that it has not been clinically reviewed.
- Before it is promoted for clinical use, someone qualified should advise on medical-device rules.

## Not in 4.0
Images and lab reports, other languages, cloud sync, prescribing, health data on a blockchain, and training models on records.

## Order
3.1 → 3.2 → 3.3 → 3.4 → 3.5 → 4.0. Measuring comes before the consultation, so each design choice can be tested. 3.4 and 3.5 can swap.

## Verification
- **Every release:** `pytest -q tests`, the RAGE conformance test, `scripts/make_manifest.py`, and headless browser runs at desktop, phone and dark.
- **3.2:** scripted tests per provider for success, bad key, rate limit, timeout and broken stream; one real call to each provider where possible.
- **3.3:** scripted models that invent, contradict, stay silent or all agree on something false; then a real panel of three larger models.
- **3.4:** wrong wallet, changed file, lost wallet with recovery code, smart wallet, deletion, and network capture.
- **3.5:** `corpus.py verify`, a licence check on every passage, and the evaluation before and after.
