"""Archived operator commands remain preserved but are not current retrieval."""
import subprocess
from homebrain.indexing import sources


def test_current_source_index_excludes_preserved_operator_history(tmp_path):
    subprocess.run(['git','init','-q',str(tmp_path)],check=True)
    for name in ('docs/OPERATOR_RU.md','docs/acceptance/archive/OPERATOR_RU.before.md'):
        path=tmp_path/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('operator guidance')
    subprocess.run(['git','-C',str(tmp_path),'add','docs'],check=True)
    assert [str(path.relative_to(tmp_path)) for path in sources(tmp_path)]==['docs/OPERATOR_RU.md']
