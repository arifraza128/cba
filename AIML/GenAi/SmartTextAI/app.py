import streamlit as st
from transformers import pipeline

st.set_page_config(
    page_title="SmartText AI",
    page_icon="🤖",
    layout="centered"
)

st.title("🤖 SmartText AI")
st.write("Your personal AI text summarizer")

@st.cache_resource
def load_model():
    return pipeline(
        "text2text-generation",
        model="google/flan-t5-small"
    )

text = st.text_area(
    "Enter your text",
    height=250,
    placeholder="Paste your article or paragraph here..."
)

if st.button("Generate Summary"):
    if not text.strip():
        st.warning("Please enter some text first.")
    else:
        with st.spinner("AI is summarizing..."):
            summarizer = load_model()
            prompt = (
                "Summarize the following text in simple and clear English:\n"
                + text
            )
            result = summarizer(
                prompt,
                max_new_tokens=100,
                do_sample=False
            )
            summary = result[0]["generated_text"]

        st.subheader("AI Summary")
        st.success(summary)

        st.download_button(
            label="Download Summary",
            data=summary,
            file_name="summary.txt",
            mime="text/plain"
        )
