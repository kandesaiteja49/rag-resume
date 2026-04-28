import chromadb

client = chromadb.PersistentClient(path="chroma_db")
collection = client.get_or_create_collection("resumes")

data = collection.get()

print("TOTAL DOCUMENTS:", len(data["documents"]))

for i in range(min(5, len(data["documents"]))):
    print("\n--- DOCUMENT ---")
    print(data["documents"][i][:300])
    print("METADATA:", data["metadatas"][i])