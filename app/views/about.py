from pathlib import Path

import streamlit as st

from draiml import __version__
from draiml.safety import CRISIS_LINES

st.title("About drAIML")
st.markdown(f"""
**drAIML {__version__}** finds what openly licensed medicine says about a question, shows where it says it, and says so when it
finds nothing.

1. **Emergencies first.** Your words are checked against fixed rules. If you write about a person, the model is also asked whether it could be an emergency. If either says yes, you get emergency guidance and no AI answer.
2. **RAGE.** The Retrieval Augmented Generative Engine searches the corpus on your computer, with several methods fused by rank.
3. **Gaps.** If the corpus does not cover the question, drAIML asks before it searches open sources, and shows the words it will send.
4. **The model.** Bonsai runs in this browser and only chooses sentences, so you read the sources' own words. Larger models are optional, and write.
5. **Checks.** Before you see what a larger model wrote, code removes invented citations, figures the source does not contain, unsupported
   claims of a cure, and advice to change a medicine without evidence. It tells you what it removed.

**“Cure”** appears only when a cited source describes one. Many conditions have treatments and no cure.

**What the checks cannot do.** They compare an answer with its sources. They cannot tell whether a source is right, or right for
you. The emergency rules recognised fewer than a third of emergencies worded in ways they had not seen, and the model as second reader still missed some. Never wait for drAIML to raise an alarm. No clinician has validated drAIML. It is not a medical device.

**Your health data belongs to you.** Handle your personal health data responsibly. drAIML does not want to know your name. It has no server for consultations and keeps no record. Each model says where your question goes. With Bonsai it
stays on this computer. A live search sends only the words you approve. You can save a consultation to your own device as `clientside.context`, remove it from the browser, and reopen it later. [How it is handled](https://github.com/AIMLdr/drAIML/blob/main/docs/PRIVACY.md)

**Emergencies.** {CRISIS_LINES}
""")
st.subheader("What building it taught us")
st.markdown("""
- **A correct citation does not make an answer safe.** Bonsai gave an adult dose as a child's dose, with every figure in the passage it cited. Small models now only quote, and doses are left out.
- **Emergency rules look better than they are.** On messages they had never seen, fixed rules caught 81 of 222.
- **A small model helps as a second reader.** Asked only whether a message could be an emergency, Bonsai caught 46 of 60.
- **Public is not the same as open.** 13,279 medical models and 5,904 datasets on Hugging Face state no licence, so the directory leaves them out.
""")
st.subheader("Links")
st.markdown("""
- **drAIML:** [how to use it](https://github.com/AIMLdr/drAIML/blob/main/docs/USAGE.md), [how it works](https://github.com/AIMLdr/drAIML/blob/main/docs/TECHNICAL.md), [safety results](https://github.com/AIMLdr/drAIML/blob/main/docs/SAFETY.md), [roadmap](https://github.com/AIMLdr/drAIML/blob/main/docs/ROADMAP.md), [organization](https://github.com/AIMLdr/drAIML/blob/main/docs/ORGANIZATION.md), [report a problem](https://github.com/AIMLdr/drAIML/issues)
- **Sources:** [MedlinePlus](https://medlineplus.gov), [NHS website](https://www.nhs.uk), [openFDA](https://open.fda.gov), [Europe PMC](https://europepmc.org), [US EPA](https://www.epa.gov/ground-water-and-drinking-water/emergency-disinfection-drinking-water), US Army manuals on [fitness](https://armypubs.army.mil/epubs/DR_pubs/DR_a/ARN45013-ATP_7-22.02-001-WEB-4.pdf) and [field hygiene](https://armypubs.army.mil/epubs/DR_pubs/DR_a/pdf/web/tc4_02x3.pdf)
- **Built with:** [RAGE](https://rage.pythai.net), [RAGEbar](https://github.com/GATERAGE/ragebar), [browseML](https://github.com/browseML/browseML), [bankML](https://github.com/cryptoAGI/bankml), [Bonsai](https://huggingface.co/prism-ml/Bonsai-1.7B-gguf)
- **PYTHAI:** [pythai.net](https://pythai.net), [Hugging Face](https://huggingface.co/PYTHAI), [mindX](https://mindx.pythai.net), [DeltaVerse](https://deltaverse.pythai.net), [AgenticPlace](https://agenticplace.pythai.net)
""")
with st.expander("The oath", expanded=True):
    st.text((Path(__file__).resolve().parents[1] / "draiml" / "oath.txt").read_text(encoding="utf-8"))
st.caption("MIT © 2025–2026 Gregory L. Magnusson · PYTHAI · RAGE and RAGEbar: GATERAGE, Apache-2.0")
