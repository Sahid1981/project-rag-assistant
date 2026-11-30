"""Query a collection and answer with source citations.

Usage:
    python ask.py <collection_name>            (interactive, stop with an empty line)
    python ask.py <collection_name> "question" (single question)
"""
import sys

from ai import CHAT_MODEL, client, collection, embed

RESULT_COUNT = 5
MAX_DISTANCE = 0.70

INSTRUCTIONS = (
    "Answer in Finnish, even though the sources are in English. "
    "Answer only from the provided source excerpts. "
    "Paraphrase the sources in your own Finnish words rather than translating sentence by sentence. "
    "If a direct quote is essential, keep it short, give it in the original language "
    "in quotation marks, and add a Finnish translation in parentheses. "
    "On first use of a technical term, give the Finnish term with the English term in parentheses, "
    "e.g. 'suuntaus, tunnistus ja seuranta (acquisition, tracking and pointing, ATP)'. "
    "Each excerpt starts with its citation in square brackets, e.g. [Kaymak ym. 2018, 1105]. "
    "Cite each claim in Finnish Harvard style using exactly that citation and page: "
    "if the claim is one sentence, put the citation inside the sentence before its final period, "
    "e.g. '... seurantaa (Kaymak ym. 2018, 1105).' "
    "If several sentences come from the same source, put the citation after the last sentence "
    "with its own period inside the parentheses, e.g. '... seurantaa. (Kaymak ym. 2018, 1105.)' "
    "If the sources do not contain the answer, say so directly and do not guess. "
    "Copy names and titles exactly as written, using the original characters "
    "such as ä, ö, – and °. Never write them as escape codes."
)

def to_search_query(question):
    """Sources are in English, so search with an English query."""
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[
            {"role": "system", "content": "Translate the question into a short English search query "
                                          "for academic sources. Keep abbreviations as they are. "
                                          "Return only the query."},
            {"role": "user", "content": question},
        ],
    )
    return response.choices[0].message.content.strip()

def search(name, question):
    query = to_search_query(question)
    print(f"Search query: {query}")
    result = collection(name).query(query_embeddings=embed([query]), n_results=RESULT_COUNT)
    matches = []
    for text, metadata, distance in zip(
        result["documents"][0], result["metadatas"][0], result["distances"][0]
    ):
        if distance <= MAX_DISTANCE:
            matches.append(
                {
                    "text": text,
                    "source": metadata["source"],
                    "page": metadata["page"],
                    "citation": metadata.get("citation", metadata["source"]),
                    "reference": metadata.get("reference", metadata["source"]),
                    "distance": distance
                })
    return matches

def build_context(matches):
    return "\n\n".join(f"[{m['citation']}, {m['page']}]\n{m['text']}" for m in matches)

def references(matches):
    return sorted({m["reference"] for m in matches})

def generate_answer(question, matches):
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[
            {"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": f"Source excerpts:\n{build_context(matches)}\n\nQuestion: {question}"},
        ],
    )
    return response.choices[0].message.content

def answer(name, question):
    matches = search(name, question)

    print("\nRetrieved chunks:")
    for m in matches:
        print(f"  {m['distance']:.3f}  ({m['citation']}, {m['page']})")
    if not matches:
        print("  (no sufficiently close matches)")
        return

    print("\n" + generate_answer(question, matches) + "\n")
    print("Lähteet:")
    for entry in references(matches):
        print(f"  {entry}")
    print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    name = sys.argv[1]
    if len(sys.argv) > 2:
        answer(name, sys.argv[2])
    else:
        while (question := input("Question: ").strip()):
            answer(name, question)