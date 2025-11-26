from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import zlib
import hashlib


class SnakeObject:
    def __init__(self, obj_type: str, content: bytes):
        self.type = obj_type
        self.content = content

    def hash(self) -> str:
        # f(<type> <size> \ 0 <content>)
        header = f"{self.type} {len(self.content)}\0".encode()
        return hashlib.sha1(header + self.content).hexdigest()

    def serialize(self) -> bytes:
        header = f"{self.type} {len(self.content)}\0".encode()
        return zlib.compress(header + self.content)

    @classmethod
    def deserialize(cls, data: bytes) -> SnakeObject:
        decompressed = zlib.decompress(data)
        null_idx = decompressed.find(b"\0")
        header = decompressed[:null_idx]
        content = decompressed[null_idx + 1 :]

        obj_type, _ = header.split(" ")

        return cls(obj_type, content)


class Blob(SnakeObject):
    def __init__(self, content: bytes):
        super().__init__("blob", content)

    def get_content(self) -> bytes:
        return self.content


class Repository:
    def __init__(self, path="."):
        self.path = Path(path).resolve()
        self.git_dir = self.path / ".snake"

        # .git / objects
        self.object_dir = self.git_dir / "objects"

        # .git/refs
        self.ref_dir = self.git_dir / "refs"
        self.heads_dir = self.ref_dir / "heads"

        # HEAD file
        self.head_file = self.git_dir / "HEAD"

        # .git/index
        self.index_file = self.git_dir / "index"

    def init(self) -> bool:
        if self.git_dir.exists():
            return False

        # Creating Directories
        self.git_dir.mkdir()

        self.object_dir.mkdir()

        self.ref_dir.mkdir()

        self.heads_dir.mkdir()

        # Create initial Head point to main a branch
        self.head_file.write_text("ref: refs/heads/master\n")

        self.save_index({})

        self.index_file.write_text(json.dumps({}, indent=2))

        print(f"Initialize empty Snake reposistory in {self.git_dir}")

        return True

    def store_object(self, obj: SnakeObject) -> str:
        obj_hash = obj.hash()
        obj_dir = self.object_dir / obj_hash[:2]
        obj_file = obj_dir / obj_hash[2:]

        if not obj_file.exists():
            obj_dir.mkdir(exist_ok=True)
            obj_file.write_bytes(obj.serialize())

        return obj_hash

    def load_index(self) -> Dict(str, str):
        if not self.index_file.exists():
            return {}
        try:
            return json.loads(self.index_file.read_text())
        except:
            return {}

    def save_index(self, index: Dict[str, str]):
        self.index_file.write_text(json.dumps({}, indent=2))

    def add_file(self, path: str):
        full_path = self.path / path
        if not full_path.exists():
            raise FileNotFoundError(f"Path {path} not found")
        # Read the file content
        content = full_path.read_bytes()
        # Create BLOB object from content
        blob = Blob(content)
        # Store the BLOB object in database (.git/objects)
        blob_hash = self.store_object(blob)
        # Update index to include the file
        index = self.load_index()
        index[path] = blob_hash
        self.save_index(index)

        print(f"Added {path}")

    def add_path(self, path: str) -> None:
        full_path = self.path / path

        if not full_path.exists():
            raise FileNotFoundError(f"Path {path} not found")

        if full_path.is_file():
            self.add_file(path)
        elif full_path.is_dir():
            self.add_directory(path)
        else:
            raise ValueError(f"{path} is neither a file nor a direcory")


def main():
    parser = argparse.ArgumentParser(description="PyGit  Snake - a simple git clone!")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Init command

    init_parser = subparsers.add_parser(
        "sinit", help="Initialize a new snake reposistory"
    )
    # Add Command

    add_parser = subparsers.add_parser(
        "sadd",
        help="Add selected files and directories to the staging area of the snake reposistory",
    )
    add_parser.add_argument("paths", nargs="Files and Directories")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    repo = Repository()

    try:
        if args.command == "sinit":
            repo = Repository()
            if not repo.init():
                print("Snake Repository already exists")
                return
        elif args.command == "sadd":
            if not repo.git_dir.exists():
                print("Not a snake reposistory")
                return

            for path in args.path:
                repo.add_path(path)

    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


main()
