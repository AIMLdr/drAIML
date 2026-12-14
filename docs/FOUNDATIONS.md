# The original drAIML, and what became of it

The first drAIML (2025) is kept unchanged in [`drAIMLfoundations.zip`](../drAIMLfoundations.zip). A test checks that not one byte of it changes:

`sha256 2a8e01c3ad79ad00d9bdaff154557833ef4791afcac83fd3ec6d58e8e03d471b`

For 4.0.0 we read every file in it and compared it with drAIML today.

## What it set out to do
> "to bridge the gap between medical expertise and accessibility [...] especially in situations where professional medical advice may not be readily available"

That is still the purpose. Its four values are still the values:

| Value | Then | Now |
|---|---|---|
| Precision | "accurate and evidence-based" | each statement carries its source, and code removes what the source does not support |
| Compassion | "acknowledging the human aspect" | what to do comes first, in plain words, with when to get help |
| Evolution | "continuously learning" | the corpus grows and its gaps are recorded. It learns from open medicine, not from what people type |
| Accountability | "taking responsibility" | test results are published, failures included |

## Its ethical principles

| Principle | How it is kept today | What is missing |
|---|---|---|
| Do no harm | fixed emergency rules run first; advice to change a medicine without evidence is removed | no clinician has reviewed it |
| Act in the person's interest | conclusion first, evidence after | not measured with patients |
| The person decides | no plan or prescription; questions to take to a clinician | |
| Treat everyone equally | free, no account, works on a phone | English only; a third of the corpus is US drug labels |
| Confidentiality | nothing is kept by drAIML; [your data stays yours](PRIVACY.md) | traffic is not yet captured in tests |
| Informed consent | an agreement before the model runs; each model says where your question goes | |
| Professional standards | sources show their kind and date | no one has advised on medical-device rules |

## Part by part

| The original | Today |
|---|---|
| `chatter.py`: OpenAI, Groq, Together, Ollama | **Kept and extended:** `engines.py`, with Bonsai in the browser, Hugging Face, Mistral, OpenRouter, Anthropic and donated compute. The original asked one at a time; now up to four can answer side by side |
| `draiml.py`: the Streamlit app | **Kept:** still Streamlit, now inside the visitor's browser instead of on a server |
| `openmind.py`: keys saved in `.env` | **Changed:** keys stay in the tab's memory. Since 4.0.1 the browser keeps them, encrypted, if you ask |
| `hippocratic.py`: emergency words, risk levels, scores for each principle | **Replaced** by `safety.py` and `verify.py`, which check the person's words and each sentence. The scores were not based on evidence |
| `socratic.py`: premises, challenge, conclusion | **Partly kept:** in Possible causes, models question each other. For other questions it is [step 5](ROADMAP.md#ten-steps) |
| `logic.py`: truth tables, contradictions | **Replaced:** health statements are rarely simply true or false. Contradiction between sources is also in step 5 |
| `medical_patterns.py`: time, severity, quality, place, risk | **Replaced** by the symptom search and the emergency rules |
| `memory.py`: conversations and decisions saved on the server | **Returned in another form:** `clientside.context`, a file on the person's own device |
| `logger.py`: logs of consultations | **Dropped:** a log of health questions is a risk with no benefit to the person |
| cost tracker | **Partly kept:** a price is shown when the service gives one |
| `oath.txt`, `prompt.txt` | **Rewritten.** The oath promised to work "without error and without bias". No one can promise that, so it now says: "I am a machine: I can be wrong." The last line is unchanged |
| "For private healthcare consultation", with Ollama | **Kept:** [Ollama](OLLAMA.md), and a [featured medical model](FEATUREDMEDICALMODEL.md) |

## What the comparison found
- **A loss, now mended.** The original raised the alarm at sixteen words, such as "stroke" and "emergency". Today's rules caught fewer: "This is an emergency" raised nothing. Rules for people who name an emergency, or describe severe belly pain, were added.
  On the 474 messages we had already collected they changed nothing: no new false alarms, and none of the emergencies still missed. The bare words "severe" and "critical" still do not raise the alarm. They bring advice on when to call for help.
- **Something missing, now back.** The original kept the conversation, so a person could return to it. Version 3 forgot everything. `clientside.context` brings that back without a server.
- **A claim we keep correcting.** The original called itself an expert that gives diagnoses. It is a tool for finding and checking what open medicine says.
