
from abc import ABC, abstractmethod

from pathlib import Path
from uuid import uuid4
import json


class BaseGenerator(ABC):

    def __init__(self, project):
        self.project = project

    @abstractmethod
    def generate(self, output_directory):
        pass

    def write_json(self, path, data):

        path = Path(path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        path.write_text(
            json.dumps(data, indent=4),
            encoding="utf-8"
        )

    def create_manifest(
        self,
        name,
        description,
        module_type
    ):

        return {
            "format_version": 2,

            "header": {
                "name": name,
                "description": description,
                "uuid": str(uuid4()),
                "version": [1, 0, 0],
                "min_engine_version": [1, 20, 0]
            },

            "modules": [
                {
                    "type": module_type,
                    "uuid": str(uuid4()),
                    "version": [1, 0, 0]
                }
            ]
        }
