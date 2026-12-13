import streamlit as st

from draiml import medicines, rag, safety, state, ui

state.init()
st.title("💊 Open medicine")
st.caption("Look up a condition or a medicine: what is used, which versions have generics, and what US patents are listed.")

q = st.text_input("Condition or medicine", placeholder="scabies, metformin, hepatitis C, ivermectin")
index = await state.evidence_index()  # noqa: F704
if not q or index is None:
    st.info("US facts only. “Generic available” means an approved generic is on the US market. It does not tell you the price, "
            "or whether the medicine suits you.", icon="ℹ️")
    st.stop()

t = safety.triage(q)
if t.emergency:
    st.error(t.banner(), icon="🚨")
    st.stop()

data = await medicines.load()  # noqa: F704
found = medicines.lookup(data, q)
hits, env = rag.search(index, q, 40, per_ref=4)
cov = rag.coverage(index, q, hits)

if found:
    st.subheader("Generics and US patents")
    for ing, e in found:
        short, text = medicines.status(e)
        with st.expander(f"**{ing.replace(';', ' + ')}** · {short}", expanded=len(found) == 1):
            st.write(text)
            st.caption("Forms: " + "; ".join(e["forms"]) + (f" · Brands: {', '.join(e['brands'])}" if e["brands"] else ""))
    st.caption(f"FDA Orange Book, as of {index.meta['built'][:10]}. Not legal advice. Is it on the WHO list of essential medicines? "
               f"[Check the WHO list]({medicines.WHO_LIST}).")

if not cov.ok and not found:
    st.warning("The corpus has no good match for this. Ask it on the Consultation page to search the open literature.")
    st.stop()

words = rag.subject_terms(q)


def about(h) -> bool:
    body = set(rag.toks(f"{h.title} {h.text}"))
    return all(any(v in body for v in rag.variants(w)) for w in words)


hits = [h for h in hits if about(h)]
reference = [h for h in hits if h.grade == "reference"][:3]
labels = [h for h in hits if h.grade == "label"]
studies = sorted((h for h in hits if h.grade not in ("reference", "label")), key=lambda h: rag.GRADES[h.grade][0])[:8]
for title, group in (("Overview", reference), ("What approved US labels say", labels[:8]), ("Studies, strongest kind first", studies)):
    if group:
        st.subheader(title)
        for h in group:
            with st.container(border=True):
                ui.passage(h.__dict__, limit=700)
st.caption(f"RAGE: {ui.legs_line(env)}")
