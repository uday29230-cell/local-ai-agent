import uuid

from langchain_chroma import Chroma
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_text_splitters import RecursiveCharacterTextSplitter

PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Answer using ONLY the retrieved text. If the retrieved text does not contain the answer, say so."),
    ("human", "Question: {question}\n\nRetrieved text:\n{context}"),
])


def chunk(text, size=300):
    splitter = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=0,
                                              separators=["\n\n", "\n", " ", ""])
    return splitter.split_text(text)


def build_store(texts, embeddings, name=None, path=None):
    """An in-memory Chroma store unless a folder is given."""
    name = name or "lc_" + uuid.uuid4().hex[:8]
    return Chroma.from_texts(texts, embedding=embeddings, collection_name=name, persist_directory=path)


def answer(question, store, llm, k=2):
    docs = store.similarity_search(question, k=k)
    context = "\n---\n".join(d.page_content for d in docs)
    chain = PROMPT | llm | StrOutputParser()
    return chain.invoke({"question": question, "context": context}), docs