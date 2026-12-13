from pathlib import Path

import streamlit as st

from draiml import __version__
from draiml.safety import CRISIS_LINES

st.title("⚕️ About drAIML")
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

**Privacy.** drAIML has no server for consultations and keeps no record. Each model says where your question goes. With Bonsai it
stays on this computer. A live search sends only the words you approve.

**Emergencies.** {CRISIS_LINES}
""")
with st.expander("The oath", expanded=True):
    st.text((Path(__file__).resolve().parents[1] / "draiml" / "oath.txt").read_text(encoding="utf-8"))
st.caption("MIT © 2025–2026 Gregory L. Magnusson · PYTHAI · RAGE and RAGEbar: GATERAGE, Apache-2.0")
