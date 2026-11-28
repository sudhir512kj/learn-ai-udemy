import streamlit as st
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import TokenTextSplitter
from langchain_core.output_parsers.string import StrOutputParser
from langchain_core.messages import SystemMessage
from langchain_core.prompts import HumanMessagePromptTemplate, ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_chroma.vectorstores import Chroma

load_dotenv()

embedding = OpenAIEmbeddings(model="text-embedding-3-small")
vectorstore = Chroma(persist_directory="data/intro-to-ai", embedding_function=embedding)
retriever = vectorstore.as_retriever(search_type="mmr", search_kwargs={"k": 1, "lambda_mult": 0.7})

PROMPT_RETRIEVING_S = "You will receive a question from a student taking the Intro to AI course. Answer the question using the context only."
PROMPT_TEMPLATE_RETRIEVING_H = "\nThis is the question: {question}\n\nThis is the context from the course transcript: {context}\n"

chat_prompt_template = ChatPromptTemplate([
    SystemMessage(content=PROMPT_RETRIEVING_S),
    HumanMessagePromptTemplate.from_template(PROMPT_TEMPLATE_RETRIEVING_H)
])

chat = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
str_output_parser = StrOutputParser()

chain = (
    {"context": retriever, "question": RunnablePassthrough()}
    | chat_prompt_template
    | chat
    | str_output_parser
)

st.title("365 Q&A Chatbot")
st.divider()

question = st.text_input("Ask a question:")

if st.button("Ask"):
    if not question:
        st.warning("⚠️ Please type your question.")
    else:
        placeholder = st.empty()
        response_text = ""
        for chunk in chain.stream(question):
            response_text += chunk
            placeholder.write(response_text)
