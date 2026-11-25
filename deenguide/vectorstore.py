from functools import lru_cache
from . import config


@lru_cache(maxsize=1)
def embeddings():
    from langchain_huggingface import HuggingFaceEmbeddings
    return HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL)


def get_store(collection: str):
    from langchain_chroma import Chroma
    assert collection in config.COLLECTIONS, collection
    return Chroma(
        collection_name=collection,
        embedding_function=embeddings(),
        persist_directory=str(config.CHROMA_DIR),
    )
