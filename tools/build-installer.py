from pathlib import Path

d = Path(__file__).resolve().parents[1] / 'clients'
out = d / 'install-wsl.sh'
out.write_text((d/'wsl.in').read_text().replace('__REPORTER__', (d/'hermes.py').read_text()))
out.chmod(0o755)
