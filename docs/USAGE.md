# Using drAIML

Open [drAIML online](https://huggingface.co/spaces/PYTHAI/drAIML), or [run it on your computer](INSTALLATION.md).

## Ask
1. The button with the cross at the top shows which model answers. Press it to [change it](#admin). To start with it is **Bonsai**, which runs in your browser: 248 MB, downloaded once after you accept the agreement.
2. Type a question, or press an example. Choose **Patient** or **Clinician**. **Clinician** turns the page blue, offers questions clinicians ask, and shows how the search ranked each source.
3. With Bonsai, the search's own quotations appear first. The choice may change when Bonsai has finished reading, which can take minutes the first time.
   Each source is named above its highlighted sentences. The full passages are under **Sources**.
4. If the corpus has no answer, drAIML shows the words it would search for. Change them if you like, then press **Search**.

The question field shows how many sources match as you type; **Matching sources** lists them. On a computer, **Undock** lets you move and resize it (arrow keys
move it too, Escape docks it). Enter asks, Shift+Enter starts a new line, and the up arrow brings back earlier questions.

Each answer has its own window. **Fold** closes it to its title, **Full screen** opens it for reading, and Escape returns. **Copy**, **Save as text** and
**Listen** are under it. The bar shows how many passages were found and which were used. Without a model you still get the evidence.

## Several questions at once
You do not have to wait. While an answer is being written, type another question and press **Ask**. It opens its own window, with its own sources and its own emergency check. Up to four are answered at the same time; more wait their turn.

- **Ask from here**, on any window, follows up on that window. The question field shows which one, and **Remove** lets go of it.
- **Choose the model.** When more than one is set up in [Admin](#admin), a list beside **Ask** says which model answers this question. **Each of these** asks every model in the list, up to four, and opens a window for each. They read the same sources, so agreement between them is weak evidence. To have them check each other, use [Possible causes](#possible-causes).
- **Where it goes.** Each model you choose receives your question. The list names the service.
- Bonsai answers one question at a time, because it uses your own computer. Models elsewhere answer side by side, and your own Ollama does as your computer allows.
- **Stop** ends every answer being written. The sources' own sentences stay.

Only text can be sent. drAIML does not read pictures, scans or sound.

## Save, finish, reopen
**Save**, beside the question, opens the panel **Save, or finish and remove**:
1. **Save clientside.context** puts the conversation in a file on your device. With a passphrase it is encrypted; nobody can recover a lost passphrase.
2. **Finish and remove** takes the conversation and your library out of this browser. Bonsai itself stays, because it holds nothing of yours.
3. To go on later, press **Reopen a conversation you saved** on the first page and choose the file.

[Your health data](PRIVACY.md) says what else can stay behind, such as your downloads folder.

## Admin
Press **Admin**, or the model's name beside it. The board at the top shows who answers, where your question goes, how many keys you hold and the data used. Open a drawer for the rest:

| Drawer | What it holds |
|---|---|
| Model | this device, a computer of yours, a service with your key, or donated compute; then the model |
| API keys | a key for each service, **Check** (free), **Remember on this device**, and **Forget all keys** |
| Bonsai on this computer | cores, graphics card, memory, download, remove |
| Answers | how many passages to read, the longest answer, temperature, and searching without asking |
| Your library and storage | [your library](#your-library), and what this browser keeps |
| Account and this tab | sign-in, donating compute, and **Clear this tab** |

If an answer is being written, Admin opens when it is finished.

## Your library
drAIML can read more about the subjects you ask about and keep it in this browser. It is off until you turn on **Let my library grow** in Admin. The first question on a subject
asks Europe PMC and openFDA for up to 25 articles; going on with it asks for 100, then 250. A search you finish in the RAGEbar counts too. Only names of topics and medicines that the
corpus knows are sent, five at most, never your question. The kept articles can show what you asked about, so leave it off on a shared computer.

## First aid
For an everyday problem, such as "swollen ankle, what should I do?", **What to do now** opens with the advice in one or two sentences, then the steps and when to get
help. It needs no model.
- If the advice depends on what happened, drAIML asks. Press the answer that fits, or write more under **Tell me more**.
- **A warning sign applies** shows emergency guidance. **Look further in the sources** runs the full search.
- The steps come from the NHS website, so they name UK services. Elsewhere, use your own emergency number or a doctor.

## Bonsai on your computer
After you agree, a strip under the header shows Bonsai arriving. Carry on reading: what the search found is already on the page.

| You want to | Do this |
|---|---|
| stop or delay the download | **Pause** or **Cancel** in the strip. A cancelled download starts again from the beginning. |
| stop an answer | **Stop** in the strip. Bonsai ends at once and frees its memory. |
| use less of your computer, or answer sooner | **Controls**, then **Processor cores**. One core is always left free. |
| use the graphics card | **Controls**. It is off until you turn it on, and is used only if it passes a check. |
| get the memory back (300 to 400 MB) | **Free the memory now**, or have it freed after 5 quiet minutes |
| remove Bonsai (248 MB) | **Remove from this browser**, pressed twice |

The strip also shows the download's speed and the time left. The same controls are in **Admin**, under **Bonsai on this computer**. Between questions it uses no processor
time, unless you [donate compute](../router/README.md).

## Possible causes
1. Choose **Possible causes** and describe what you feel, where, and for how long. Leave out anything that identifies you.
2. Choose up to four models under **Models on the panel**. Bonsai is there already. Press **Add models in Admin** to enter a service's key or
   find models on your computer. With no model, the sources answer alone.
3. Each condition shows which models named it, which doubt it, your own words that match, and the source's sentence. Use **Add or correct a detail** to look again.

This is a list to raise with a clinician, not a diagnosis. Any model can raise the emergency alarm, and small ones often do so wrongly: the page says
which one did. See [SAFETY.md](SAFETY.md#possible-causes) for what was measured. With Bonsai it takes one to three minutes on an older computer.

## Who answers, and where your question goes

| Choice | Your question goes to |
|---|---|
| Bonsai | nowhere: it stays in your browser |
| drAIML.dmind, donated compute | another visitor's computer. Not private. |
| This computer, or your own address | the address shown. drAIML looks for Ollama, llama.cpp, vLLM and LM Studio. |
| Hugging Face, Groq, Mistral, Together, OpenRouter | that company, under your account or key. Together passes some models' questions to another company, and the page says which. |
| Anthropic, OpenAI, xAI (Grok) | that company, under your key. Their models are not open. |
| Ollama cloud | ollama.com, under your key |

Keys are forgotten when the tab closes, unless you turn on **Remember on this device** in **Admin**, under **API keys**. Leave it off on a shared computer. A Hugging Face sign-in stays until you sign out or it expires. The page shows a price when the service gives one; the service bills you, not drAIML.
Leave out names, dates of birth and anything else that identifies a person, whichever model you use.

To set one up, see [Ollama](OLLAMA.md) (local and cloud), [Hugging Face](HUGGINGFACE.md), or [other local servers](INSTALLATION.md#use-a-model-on-your-computer).

## Look things up
- **RAGEbar** (top of every page): searches the corpus as you type, in your browser.
- **Open medicine:** a condition or medicine, its generics, listed US patents, label text and studies.
- **Models and datasets:** a shortlist checked against the Hub, and the full list of open medical repositories.

### Find a dataset
Open **Models and datasets**, then **Datasets**, then **Open the list**.
1. The list shows every open medical dataset drAIML knows. It then asks Hugging Face what was added, changed, closed or given another licence since the list was made, and marks those **new** or **changed**.
2. Type words, or choose a **category**, such as Scans and X-rays or Mental health. Categories are guessed from names and topics. Copies of other datasets are left out unless you tick **Show copies too**. Then choose an order, or press **Ask Hugging Face for “…”** to look for the same words on the Hub now. Matches without a medical tag are marked **untagged**.
3. Choose a row to see its latest changes, read its first rows, and **find words inside it**. Hugging Face prepares a dataset the first time it is searched, which can take a minute.

Your words go to Hugging Face only when you press **Ask** or search inside a dataset, so leave out anything that identifies a person. The answer to "what is new" is kept for six hours; **Check again** asks now.
Two of these datasets can answer, when the corpus does not cover a question and you agree to search: [which, and why](INGEST.md#datasets-that-can-answer). The others are not checked, and drAIML does not answer from them.

## Exercises
Choose **Physio and sport**, then ask about a part of the body, an injury, a warm-up or a return to sport. The answer comes from studies and health pages, as always. Under it, **Exercises, step by step** shows up to four
complete exercises in the source's own words: what to do, how long, how often.
- Gentle exercises come from the NHS website. Harder ones come from a US Army manual, and say so.
- If you mention pain, an injury or a condition, only the gentle ones are shown. They are general exercises, not chosen for you: ask a physiotherapist which suit you.
- With a warning sign, a fresh injury, an operation or a pregnancy in your question, none are shown.

## When something goes wrong

| You see | Do this |
|---|---|
| "The corpus does not cover this well" | Change the words, or press **Search** to look in Europe PMC, openFDA and open datasets. Only the words shown are sent. |
| An emergency warning you did not expect | If it is not happening now, press the button under it to go on. |
| "did not answer" after a model's name | The others continue. The reason follows: often a wrong key, or no credit left. |
| Bonsai is slow | It can take minutes on an older computer. [WebGPU](../webgpu/README.md) can make it faster. |
| No models found on your computer | Follow the steps shown. More help: [Ollama](OLLAMA.md#when-something-goes-wrong). |
| A wrong or unsafe answer | [Report it](https://github.com/AIMLdr/drAIML/issues). Issues are public, so leave out health details. |
