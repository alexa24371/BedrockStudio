
from abc import ABC, abstractmethod

from pathlib import Path
from uuid import UUID, uuid5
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

        namespace = UUID("c9d2a8e4-8f86-4b2a-a9e1-9ca6c2dc1e5d")
        header_uuid = str(uuid5(namespace, f"{name}:header"))
        module_uuid = str(uuid5(namespace, f"{name}:module:{module_type}"))
        return {
            "format_version": 2,

            "header": {
                "name": name,
                "description": description,
                "uuid": header_uuid,
                "version": [1, 0, 0],
                "min_engine_version": [1, 21, 0]
            },

            "modules": [
                {
                    "type": module_type,
                    "uuid": module_uuid,
                    "version": [1, 0, 0]
                }
            ]
        }
