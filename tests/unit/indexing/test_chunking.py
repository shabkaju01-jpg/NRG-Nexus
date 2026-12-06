import re

from tests.conftest import create_entry

from nrg_nexus.indexing.artifact_reader import ArtifactReader
from nrg_nexus.indexing.chunking.child import ChildChunker
from nrg_nexus.indexing.chunking.parent import ParentChunker
from nrg_nexus.indexing.config import ChunkingConfig


class WordTokenizer:
    def offsets(self, text):
        return [match.span() for match in re.finditer(r"\S+", text)]

    def count(self, text):
        return len(self.offsets(text)) + 2


def test_large_segment_fidelity_and_determinism(tmp_path, service):
    source = " ".join(f"{index} MWh" for index in range(720))
    entry = create_entry(tmp_path, "repeated.txt", "ENERGY", source.encode())
    service.ingest_batch([entry], tmp_path)
    document = service.registry.list_documents()[0]
    version = service.registry.get_current_version(document["document_id"])
    artifact = ArtifactReader(tmp_path, tmp_path / "artifacts", 32000).read(
        document, version
    )
    config = ChunkingConfig()
    tokenizer = WordTokenizer()
    chunker = ParentChunker(config, tokenizer)
    contexts = list(chunker.split(artifact))
    assert len(contexts) > 1
    assert "".join(context.chunk.text for context in contexts) == source
    assert contexts == list(chunker.split(artifact))
    for context in contexts:
        parent = context.chunk
        assert parent.token_count <= 800
        children = list(ChildChunker(config, tokenizer).split(artifact, context))
        assert children[0].start_offset == parent.start_offset
        assert children[-1].end_offset == parent.end_offset
        assert len({child.child_chunk_id for child in children}) == len(children)
        for child in children:
            assert child.parent_chunk_id == parent.parent_chunk_id
            assert child.version_id == parent.version_id
            assert child.segment_ids == parent.segment_ids
            assert child.token_count <= 256
            start = child.start_offset - parent.start_offset
            end = child.end_offset - parent.start_offset
            assert child.text == parent.text[start:end]
        for before, after in zip(children, children[1:]):
            assert before.end_offset > after.start_offset
