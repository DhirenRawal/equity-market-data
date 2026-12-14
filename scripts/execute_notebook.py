import argparse
import os
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]


def execute_in_process(notebook):
    """Execute ordinary Python cells when a restricted host cannot start a kernel."""
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output

    shell = InteractiveShell.instance()
    shell.ast_node_interactivity = "none"
    count = 0
    for cell in notebook.cells:
        if cell.cell_type != "code":
            continue
        count += 1
        cell.outputs = []
        with capture_output(stdout=True, stderr=True, display=True) as captured:
            result = shell.run_cell(cell.source, store_history=True)
        if result.error_before_exec or result.error_in_exec:
            raise RuntimeError(f"Notebook cell {count} failed") from (
                result.error_before_exec or result.error_in_exec
            )
        if captured.stdout:
            cell.outputs.append(
                nbformat.v4.new_output("stream", name="stdout", text=captured.stdout)
            )
        if captured.stderr:
            cell.outputs.append(
                nbformat.v4.new_output("stream", name="stderr", text=captured.stderr)
            )
        for output in captured.outputs:
            cell.outputs.append(
                nbformat.v4.new_output(
                    "display_data", data=output.data, metadata=output.metadata or {}
                )
            )
        cell.execution_count = count
    notebook.metadata["execution_method"] = (
        "IPython in-process; all Python cells executed sequentially"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--in-process",
        action="store_true",
        help="Use IPython directly on hosts that prohibit kernel sockets",
    )
    args = parser.parse_args()
    path = ROOT / "notebooks/eda.ipynb"
    notebook = nbformat.read(path, as_version=4)
    if args.in_process:
        previous = Path.cwd()
        try:
            os.chdir(ROOT)
            execute_in_process(notebook)
        finally:
            os.chdir(previous)
    else:
        client = NotebookClient(
            notebook,
            timeout=300,
            kernel_name="python3",
            resources={"metadata": {"path": str(ROOT)}},
        )
        client.execute()
        notebook.metadata["execution_method"] = "Jupyter kernel via nbclient"
    nbformat.write(notebook, path)
    print(f"Executed {path.name}: {sum(c.cell_type == 'code' for c in notebook.cells)} code cells")


if __name__ == "__main__":
    main()
