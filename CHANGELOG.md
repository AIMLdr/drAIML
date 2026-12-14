# Changelog

## 4.0.1 (2026-12-14)
- **The corpus grows from open datasets.** When a question is not covered and you agree to search, drAIML also looks in two datasets it has checked: answers from US health institutes, and Wikipedia's medical articles. What it finds can answer, and joins your library if that is on. [Which, and why](docs/INGEST.md#datasets-that-can-answer). Other datasets on the subject are named, not used.
- **Grok, from xAI,** can answer with your own key. It is a closed model. Tested with scripted replies, not yet with a real key.
- **Remember on this device.** Turn it on in Admin and your keys, model and settings are there next time, encrypted in this browser. It is off until you ask. **Forget all keys**, **Clear this tab** and **Finish and remove** all remove them.
- **Free plans last longer.** drAIML sends one question at a time to each service, stays under the allowances it knows, and waits when a service says it is busy. Choose **Steady** for a paid plan. Admin says what each service publishes about free use.

## 4.0.0 (2026-12-14)
Released without meeting all the conditions once set for 4.0. [The roadmap](docs/ROADMAP.md) says which, and carries them into ten numbered steps.

- **Your health data belongs to you.** The agreement now says so in plain words, and is asked again. You can save a consultation to your own device as `clientside.context`, with a passphrase if you like, remove everything from the browser with **Finish and remove**, and reopen the file later. See [Your health data](docs/PRIVACY.md).
- **Several questions at once.** While one answer is being written, ask another: each opens its own window. **Ask from here** on any window follows up on that window. With more than one model set up, choose which answers, or ask up to four of them the same question.
- **Two new buttons beside the question, only when they help.** **Stop** ends the answers being written. **Save** opens the panel to save or finish.
- **Sanitation.** Safe water, clean hands, waste and field hygiene, from the US EPA and a US Army manual, with studies. The corpus has 27,528 passages. Setting up a sterile field is still not covered.
- **Featured medical model:** [II-Medical-8B](docs/FEATUREDMEDICALMODEL.md) through Ollama, with a card, and how to run your own drAIML. Not tested here; its makers say it is not for medical use.
- **Compared with [the original drAIML](docs/FOUNDATIONS.md).** Found and fixed: "This is an emergency" raised no alarm. Severe belly pain now does too.
- **Tests:** a guide to field tests and sanitised testing, and a scan that keeps real people's details out of the test files.
- The website has an expanding menu of topics, documents, sources and datasets. Every public project of the organization is [on one page](docs/ORGANIZATION.md).
- **The organization map lists every dataset:** all 11,478 open medical dataset repositories, [by category and publisher](directory/datasets/README.md). Before, only the most liked could be read without the app.
- [A design for taking in folders and datasets](docs/INGEST.md), with what we learned from md-embed. Not built in: a check found that it could return an adult dose for a child.
- Fixed: rebuilding the whole corpus failed, because it called a function that had been renamed.
- "Sterilise" and "sterilize" now find the same passages. Searches sent to other sites are no longer kept in the browser's cache.

## 3.3.2 (2026-12-14)
- **Datasets: always the current list.** The page asks Hugging Face what was added, changed or closed since the saved list, and marks what is new. You can search the Hub for your words, see a dataset's latest changes, and search inside it.
- **The datasets are mapped.** Each is in one of 23 categories, copies are traced to their original and set aside, and every update records what is new, changed or gone. The method and the Hub client come from [repomapper](https://github.com/cryptoAGI/repomapper).
- **Physio and sport.** Physiotherapy now covers sports therapy, and shows whole exercises step by step, from the NHS website and a US Army manual. Fixed rules choose them; warning signs, operations and fresh injuries get none.
- **The corpus has 27,407 passages** (26,603 before), with about 350 more studies on injuries, rehabilitation and training. Of 94 such questions, 5 are not covered; it was 27.
- Runner's knee, jumper's knee, golfer's elbow and other everyday names now find their studies.
- Fixed: a new search in the dataset list could open a row nobody had chosen.

## 3.3.1 (2026-12-14)
- **Admin.** One page for the model, API keys, Bonsai, answers, your library and storage. A board at the top shows who answers and where your question goes; each drawer opens for the detail.
- **The header shows which model answers**, beside drAIML's cross. Press it to change the model.
- **Anthropic (Claude)** can answer, with your own key. Tested with scripted replies, not yet with a real key. OpenAI was there already.
- **Clinician** turns the page blue and offers questions clinicians ask, for each kind of question. A test checks that the corpus covers every one.
- **The corpus is larger:** 26,603 passages, up from 18,449, with 1,430 from guidelines (62 before) and the NHS website's health topics. Of 87 everyday topics, 4 lack a plain source; it was 26.
- **Your own library.** drAIML can read more about the subjects you ask about and keep it in your browser. It is off until you turn it on.
- **The download shows its speed**, the time left, and the data used. A cut connection picks up where it stopped.
- **Fixed: a sentence could cite a passage about something else.** Most of these are now removed. See [docs/SAFETY.md](docs/SAFETY.md#answers).

## 3.2.5 (2026-12-13)
- **First aid comes first.** "Swollen ankle, what should I do?" used to return ten studies and no advice. It now opens with what to do (rest it, wrapped ice, support,
  raise it), asks what happened, then gives the steps and the signs that need a doctor. It needs no model and no download.
- **46 first aid and self-care topics** in the NHS website's own words, each with its link and date. They are in the corpus too.
- **An answer that cannot be shown no longer ends in a list of studies.** drAIML gives the sources' best sentences, or says plainly that they do not answer the question,
  and asks for more detail. The sources stay folded.
- Emergency guidance for an injury also shows what to do while you wait.
- Fixed: the page could slide down to the end of a new answer, mostly on phones.

## 3.2.4 (2026-12-13)
- **Mistral AI** can answer, with your own key.
- **Together AI** works again: the models drAIML suggested are no longer offered there. Models that Together passes to another company are marked.
- **A model that gives no answer to the emergency check no longer counts as "not an emergency".** The page says the check was not made, and larger models get more room to think first.
- Tested with scripted replies and with a wrong key at both services. No real question has been answered by either yet.
- **[draiml.pythai.net](https://draiml.pythai.net) is a new website** that says what drAIML does, where a question goes and how far to trust it.
- Measured: `qwen3:0.6b` as a second reader caught 22 of 30 emergencies and flagged 6 of 30 everyday messages. It did not improve possible causes. See
  [docs/SAFETY.md](docs/SAFETY.md).
- Tests now check the website, the links between the docs, and that published figures match the saved results.

## 3.2.3 (2026-12-13)
- Fixed: inside the huggingface.co page, drAIML said no model server was running even when one was. Browsers block that page from reaching your computer, so it now
  says so and links to drAIML in its own tab.

## 3.2.2 (2026-12-13)
- **Larger models on your own Ollama now read all the sources.** On most computers Ollama reads 4,096 tokens and drops the rest without saying so; drAIML's sources and
  answer can need twice that. It now asks for enough room.
- **Choosing "This computer" looks for models by itself**, picks one likely to fit, and shows each one's size. If there are none, it says which one thing is missing
  (not running, not allowed, no model) with the steps for Linux, macOS or Windows.
- Errors from a model on your computer say what to do: not enough memory, not downloaded, or no Ollama cloud credit.
- The search's quotations show while your own model works. Leaving a question ends the model's work too.
- Fixed: a letter such as "é" could be damaged while an answer arrived.
- Docs: step-by-step guides for [Ollama](docs/OLLAMA.md) and [Hugging Face](docs/HUGGINGFACE.md). Fixed: the advice for Ollama on Linux did not work when it already runs in the background.

## 3.2.1 (2026-12-13)
- **Fixed: agreeing to run Bonsai looked as if nothing had happened.** The agreement stayed over the page for the whole download, and on a phone its progress was
  below the edge of the screen. It now closes at once, is shorter, and fits a phone.
- **See the model arrive.** A strip under the header shows each part of the download, its speed and the time left. Pause it, resume it or cancel it.
- **Control what it uses.** While Bonsai answers, the strip shows the processor cores in use and a Stop button that ends it at once. Under **Controls**: how many
  cores, the graphics card, freeing its memory, and removing it.
- The search's own quotations appear while Bonsai downloads, and stay if you stop it.

## 3.2.0 (2026-12-13)
- **More ways to run a model:** local servers found by a button (Ollama, llama.cpp, vLLM), Ollama cloud, OpenRouter and OpenAI. Each says where your question
  goes, what it costs when the service tells us, and whether the model is open.
- `serve.py` can pass requests to Ollama cloud, which refuses calls from web pages. It listens only on your own computer and keeps nothing.
- **Possible causes finds a fitting condition about twice as often:** 37 of 53 new descriptions, against 18 before, with the sources alone.
- **Emergency rules cover more wordings**, among them many tablets at once, snake bites, a cold white leg, and fever during chemotherapy. On new wordings
  they still miss most: see [docs/SAFETY.md](docs/SAFETY.md).
- `tests/evaluate.py` measures the search, one model, or several, with the app's own code. A run that costs money needs a cap.
- A reply that was cut off is reported, not shown as an answer. The same model reached two ways counts once.
- Docs: a shorter README, [Installation](docs/INSTALLATION.md), [Technical](docs/TECHNICAL.md), a [test guide](tests/README.md) with results, and `llms.txt` for programs and AI agents.
- Fixed: every second change of "Who answers" was lost, and its button showed the choice before.

## 3.1.0 (2026-12-13)
- [The roadmap to version 4](docs/ROADMAP.md).
- **Possible causes**: describe what you feel and several models look at it together (up to four, and the sources always). Each suggests causes by itself,
  then larger models say which suggestions do not fit. Only conditions whose patient page links them to what you wrote are shown, in that page's words.
- **Question field**, adapted from Professor Codephreak's ultimate-input-field: undock, move, resize, recall earlier questions with the up arrow, RAGEbar
  matches in the field, and an emergency warning as you type. If it cannot start, Streamlit's own box shows.
- **Response windows**: each answer has a title bar (fold, full screen), bars for the sources read and the models that agree, and copy, save and listen.
  Listen uses only voices on the device.
- Deeper colours: bottle-green frame, pale glass background, panels with drawn edges and a solid foot, in light and dark.
- README rewritten: what building drAIML taught us, where answers come from, dataset links, and the PYTHAI projects behind it. The About page has the same.
- `docs/MODELS_AND_DATASETS.md`: every shortlisted model and dataset with its link and licence, written by `scripts/make_lists.py`.

## 3.0.0 (2026-12-12)

Built on v2.0.0 (Space `PYTHAI/drAIML`, commit `308911d`).

**Safety**
- v2's emergency check missed 29 of 36 test phrasings, among them "I can’t breathe" typed with a curly apostrophe. New rules, advice above every
  answer about a person, and the model as a second reader before it answers. Measured results are in [docs/SAFETY.md](docs/SAFETY.md).
- An emergency stops the consultation: no model is asked.
- v2's "Hippocratic review" scored dangerous advice as low risk. It is replaced by checks that remove unsupported figures, cures, citations and
  medicine changes before an answer is shown.
- Small models no longer write medical text: drAIML shows the sources' own sentences and leaves out doses.

**Interface**
- The question box comes first. Pages are in one top bar, and engine settings are behind "Answered by".
- Quoted answers look like a marked-up leaflet: each source is named above its own sentences, which are highlighted.
- Quotations from the search appear while Bonsai is still reading.
- Set in Atkinson Hyperlegible Next, a typeface for readers with low vision. Emergency numbers can be tapped on a phone.
- A question that names its own subject no longer borrows words from the question before it.

**Corpus**
- Exam questions, AI-written cases and text of unclear origin are gone. Answers come from MedlinePlus, FDA labels and openly licensed research.
- `scripts/corpus.py` builds it. Gaps reported from consultations become searches in the next build.
- When the corpus has no answer, drAIML offers a live search of Europe PMC and openFDA with words the person approves.

**RAGE**
- Search is the `ragesearch/1` standard: several methods fused by rank. The RAGEbar searches the corpus from every page, inside the browser.

**New pages**
- Open medicine: generics and listed US patents. Corpus: sources, licences, search. Models and datasets: a checked shortlist and a list of every open
  medical model and dataset found on Hugging Face.

**Changed**
- Bonsai in this browser is the default. Every engine says where the question goes. Donated compute is marked as not private.

**Removed**
- The side-by-side second opinion, the live dataset preview, and v1's unused reasoning modules. v1 is complete in `drAIMLfoundations.zip`.

## 2.0.0
Streamlit in the browser, Bonsai through browseML, donated compute. On Hugging Face.

## 1.0
The original app, in `drAIMLfoundations.zip`.
