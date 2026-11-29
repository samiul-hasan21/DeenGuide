"""Build the ChromaDB collections: python -m scripts.ingest_data"""
from deenguide.ingest import ingest_all

if __name__ == "__main__":
    print(ingest_all())
