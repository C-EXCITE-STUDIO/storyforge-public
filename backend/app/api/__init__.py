from flask import Blueprint

graph_bp = Blueprint('graph', __name__)
core_engine_bp = Blueprint('core_engine', __name__)
cockpit_bp = Blueprint('cockpit', __name__)
research_bp = Blueprint('research', __name__)
report_bp = Blueprint('report', __name__)
style_bp = Blueprint('style', __name__)

# New Blueprints for Decomposition
project_bp = Blueprint('project', __name__)
ontology_bp = Blueprint('ontology', __name__)
character_bp = Blueprint('character', __name__)
simulation_bp = Blueprint('simulation', __name__)
chapter_bp = Blueprint('chapter', __name__)
vault_bp = Blueprint('vault', __name__)
task_bp = Blueprint('task', __name__)

from . import graph  # noqa: E402, F401
from . import core_engine_api  # noqa: E402, F401
from . import project  # noqa: E402, F401
from . import ontology  # noqa: E402, F401
from . import character_api  # noqa: E402, F401
from . import simulation_api  # noqa: E402, F401
from . import chapter_api  # noqa: E402, F401
from . import vault_api  # noqa: E402, F401
from . import task_api  # noqa: E402, F401
from . import cockpit  # noqa: E402, F401
from . import research  # noqa: E402, F401
from . import report  # noqa: E402, F401
from . import style  # noqa: E402, F401

