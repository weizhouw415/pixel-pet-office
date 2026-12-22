from pathlib import Path


def render(d):
    files = ''.join(f"cat > \"$dir/{name}\" <<'OFFICE_FILE'\n{(d/name).read_text()}OFFICE_FILE\n"
                    for name in ('task_hook.py', 'HOOK.yaml', 'install-hook.sh'))
    return (d/'wsl.in').read_text().replace('__HOOK_FILES__', files).replace('__REPORTER__', (d/'hermes.py').read_text())


if __name__ == '__main__':
    d = Path(__file__).resolve().parents[1] / 'clients'
    out = d / 'install-wsl.sh'
    out.write_text(render(d))
    out.chmod(0o755)
