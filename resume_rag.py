import os
import uuid
import pdfplumber
import chromadb
from sentence_transformers import SentenceTransformer
from utils import clean_text, extract_metadata, extract_sections

# ✅ Use persistent client (NEW Chroma way)
client = chromadb.PersistentClient(path="chroma_db")

# ✅ Reset collection (clean run)
try:
    client.delete_collection("resumes")
    print("🧹 Old collection deleted")
except:
    print("ℹ️ No existing collection found")

collection = client.get_or_create_collection(name="resumes")

# ✅ Load embedding model once
model = SentenceTransformer("all-MiniLM-L6-v2")


def chunk_by_sections(text):
    sections = extract_sections(text)
    chunks = []

    for section, content in sections.items():
        if content.strip():
            chunks.append(f"{section.upper()}: {content.strip()}")

    # ✅ Fallback if regex fails
    if not chunks:
        chunks = [text[:500]]  # take first 500 chars

    return chunks


def read_file(path, file):
    if file.endswith(".pdf"):
        with pdfplumber.open(path) as pdf:
            return "\n".join([page.extract_text() or "" for page in pdf.pages])
    else:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()


def load_resumes(folder_path):
    total_chunks = 0
    total_files = 0

    for file in os.listdir(folder_path):
        if not (file.endswith(".pdf") or file.endswith(".txt")):
            continue

        total_files += 1
        path = os.path.join(folder_path, file)

        print(f"\n📄 Processing: {file}")

        text = read_file(path, file)

        print("📏 Raw text length:", len(text))

        if not text.strip():
            print("⚠️ Empty file, skipping")
            continue

        text = clean_text(text)

        metadata = extract_metadata(text, path)

        chunks = chunk_by_sections(text)

        print("🧩 Chunks created:", len(chunks))

        for i, chunk in enumerate(chunks):
            embedding = model.encode(chunk).tolist()

            collection.add(
                documents=[chunk],
                embeddings=[embedding],
                metadatas=[metadata],
                ids=[str(uuid.uuid4())]  # ✅ safer unique IDs
            )

            total_chunks += 1

    print("\n==============================")
    print(f"✅ Files processed: {total_files}")
    print(f"✅ Total chunks stored: {total_chunks}")
    print("==============================\n")


if __name__ == "__main__":
    load_resumes("data/resumes")