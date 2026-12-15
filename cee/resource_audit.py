"""Offline 05.5 audit. Optional PyYAML; no network or dispatch."""
import argparse
import json
import re
from pathlib import Path

from .resources import preflight

def inventory(root: Path) -> dict:
    import yaml

    class WorkflowLoader(yaml.SafeLoader):
        pass

    # GitHub's "on" is a string; limit bool resolution to true/false.
    WorkflowLoader.yaml_implicit_resolvers = {
        key:[(tag,pattern) for tag,pattern in items if tag != "tag:yaml.org,2002:bool"]
        for key,items in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }
    WorkflowLoader.add_implicit_resolver("tag:yaml.org,2002:bool",
                                         re.compile(r"^(true|false)$"),list("tf"))

    def mapping(loader,node):
        result={}
        for key,value in node.value:
            k=loader.construct_object(key)
            if type(k) is not str or k in result:
                raise ValueError("non-string or duplicate workflow key")
            result[k]=loader.construct_object(value)
        return result

    WorkflowLoader.add_constructor("tag:yaml.org,2002:map",mapping)
    source=root/".github"/"workflows"
    return {p.relative_to(root).as_posix():yaml.load(p.read_text(encoding="utf-8"),Loader=WorkflowLoader)
            for p in source.iterdir() if p.suffix in {".yml",".yaml"}}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository",required=True)
    parser.add_argument("--visibility",required=True)
    parser.add_argument("--active",type=int,required=True)
    parser.add_argument("--standard-free-confirmed",action="store_true")
    args=parser.parse_args()
    print(json.dumps(preflight(inventory(Path.cwd()),repository=args.repository,
                            visibility=args.visibility,pending_or_running=args.active,
                            standard_free_confirmed=args.standard_free_confirmed),indent=2))

if __name__=="__main__":
    main()
