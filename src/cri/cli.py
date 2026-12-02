"""Command line: ``cri generate``, ``cri validate``, ``cri report``, ``cri pulse``,
``cri powerbi-export``
and ``cri learn check|hint|build``.

Built on argparse (CLAUDE.md: no click/typer). Messages are in Hungarian. Exit code
is 0 on success, 1 when a check fails or the data has findings, 2 on wrong usage.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

__all__ = ["main"]


def _generate(args: argparse.Namespace) -> int:
    from cri.simulator.config import SimulatorConfig
    from cri.simulator.output import write_run
    from cri.simulator.run import simulate

    config = SimulatorConfig(seed=args.seed)
    run = simulate(config, defects=args.with_defects)
    target = Path(args.out) / f"seed-{args.seed}"
    manifest = write_run(run.tables, config, target / "clean", run.truths)
    print(f"Tiszta adat: {manifest.parent}")
    if run.dirty is not None:
        dirty = write_run(
            run.dirty.frames, config, target / "dirty", load_core=False, defects=run.dirty.defects
        )
        print(f"Piszkos másolat ({len(run.dirty.defects)} várt jelzés): {dirty.parent}")
    return 0


def _validate(args: argparse.Namespace) -> int:
    from cri import db
    from cri.schema.contracts import validate_database

    path = Path(args.path)
    database = path / "alpenkorn.duckdb" if path.is_dir() else path
    if not database.is_file():
        print(f"Nem találom az adatbázist: {database}", file=sys.stderr)
        return 2
    con = db.connect(database, read_only=True)
    try:
        report = validate_database(con)
    finally:
        con.close()
    markdown = report.to_markdown()
    if args.report:
        Path(args.report).write_text(markdown, "utf-8")
        print(f"Jelentés: {args.report} ({len(report.findings)} hiba)")
    else:
        print(markdown)
    return 1 if report.has_findings else 0


def _report(args: argparse.Namespace) -> int:
    import datetime as dt

    import cri
    from cri import db
    from cri.report import LANGUAGES, ReportMeta, net_revenue_check
    from cri.report.premium import BrowserMissingError, premium_report

    path = Path(args.path)
    database = path / "alpenkorn.duckdb" if path.is_dir() else path
    if not database.is_file():
        print(f"Nem találom az adatbázist: {database}", file=sys.stderr)
        return 2
    meta = ReportMeta(
        client_name=args.client,
        report_date=args.date or dt.date.today().isoformat(),
        dataset_label=args.label,
        run_id=args.run_id,
        code_version=cri.__version__,
        approved_by=(args.approved_by or "").strip() or None,
        synthetic=args.synthetic,
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    langs = LANGUAGES if args.lang == "all" else (args.lang,)
    con = db.connect(database, read_only=True)
    try:
        draft = "" if meta.approved_by else "_draft"
        for lang in langs:
            if args.kind in ("premium", "all"):
                target = out / f"net-revenue-check_{lang}{draft}.pdf"
                try:
                    target.write_bytes(premium_report(con, meta, lang))
                except BrowserMissingError as error:
                    print(f"Hiba: {error}", file=sys.stderr)
                    return 1
                print(f"Riport: {target}")
            if args.kind in ("detail", "all"):
                target = out / f"net-revenue-check-detail_{lang}{draft}.pdf"
                target.write_bytes(net_revenue_check(con, meta, lang))
                print(f"Részletes melléklet: {target}")
    finally:
        con.close()
    if not meta.approved_by:
        print("Tervezet: ügyfélnek csak Fruzsina jóváhagyása után (--approved-by) mehet ki.")
    return 0


def _pulse(args: argparse.Namespace) -> int:
    import datetime as dt

    import cri
    from cri import db
    from cri.report import LANGUAGES, ReportMeta
    from cri.report.premium import BrowserMissingError
    from cri.report.pulse import pulse_report

    path = Path(args.path)
    database = path / "alpenkorn.duckdb" if path.is_dir() else path
    if not database.is_file():
        print(f"Nem találom az adatbázist: {database}", file=sys.stderr)
        return 2
    meta = ReportMeta(
        client_name=args.client,
        report_date=args.date or dt.date.today().isoformat(),
        dataset_label=args.label,
        run_id=args.run_id,
        code_version=cri.__version__,
        approved_by=(args.approved_by or "").strip() or None,
        synthetic=args.synthetic,
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    langs = LANGUAGES if args.lang == "all" else (args.lang,)
    con = db.connect(database, read_only=True)
    try:
        for lang in langs:
            pdf = pulse_report(con, meta, lang, args.month)
            name = f"commercial-pulse_{args.month or 'latest'}_{lang}"
            target = out / f"{name}{'' if meta.approved_by else '_draft'}.pdf"
            target.write_bytes(pdf)
            print(f"Commercial Pulse: {target}")
    except BrowserMissingError as error:
        print(f"Hiba: {error}", file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"Hiba: {error}", file=sys.stderr)
        return 2
    finally:
        con.close()
    return 0


def _powerbi_export(args: argparse.Namespace) -> int:
    from cri.powerbi import export_spike

    totals = export_spike(Path(args.run), Path(args.out))
    print(f"Power BI-próba fájljai: {totals.parent}")
    print(f"Kontrollösszegek: {totals}")
    return 0


def _bi_export(args: argparse.Namespace) -> int:
    from cri import db
    from cri.bi import CURRENT_DIR, export_bi, publish
    from cri.workspace.catalog import Workspace
    from cri.workspace.pipeline import DATABASE_NAME

    ws = Workspace(args.workspace)
    ready = [u for u in ws.list_uploads() if u["status"] == "ready"]
    if args.upload:
        ready = [u for u in ready if u["upload_id"] == args.upload]
    if not ready:
        print("Nincs hibátlanul feldolgozott feltöltés; előbb importálj adatot.")
        return 1
    upload = ready[0]  # newest first
    folder = ws.upload_dir(upload["client_id"], upload["upload_id"])
    con = db.connect(folder / DATABASE_NAME, read_only=True)
    try:
        export_bi(con, folder / "bi")
    finally:
        con.close()
    publish(folder / "bi", ws.root / CURRENT_DIR)
    print(f"BI-táblák: {(ws.root / CURRENT_DIR).resolve()} ({upload['upload_id']})")
    return 0


def _serve(args: argparse.Namespace) -> int:
    try:
        import uvicorn

        from cri.api import create_app
    except ImportError:
        print("Az API-hoz az api függőségi csoport kell: uv sync --group api")
        return 1
    from cri.workspace.catalog import Workspace

    print(f"CRI API: http://{args.host}:{args.port}/api/health · munkaterület: {args.workspace}")
    uvicorn.run(create_app(Workspace(args.workspace)), host=args.host, port=args.port)
    return 0


def _frontend_demo(args: argparse.Namespace) -> int:
    from cri.frontend_demo import export_demo

    pdf_dir = Path(args.pdf_out) if args.pdf_out else None
    for path in export_demo(Path(args.out), pdf_dir=pdf_dir):
        print(f"Demóadat: {path}")
    return 0


def _learn_check(args: argparse.Namespace) -> int:
    from cri.learning.checker import check_file

    result = check_file(args.lesson, Path(args.answer), record_progress=not args.no_progress)
    print(result)
    return 0 if result.passed else 1


def _learn_build(args: argparse.Namespace) -> int:
    from cri.learning.build_notebooks import build_all

    for path in build_all():
        print(f"Notebook: {path}")
    print("Megnyitás: uv run --group learn jupyter lab")
    return 0


def _learn_hint(args: argparse.Namespace) -> int:
    from cri.learning.checker import hint

    print(hint(args.lesson, args.level))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cri", description="Commercial & Revenue Intelligence")
    commands = parser.add_subparsers(dest="command", required=True)

    generate = commands.add_parser("generate", help="Alpenkorn Foods adat generálása")
    generate.add_argument("--seed", type=int, default=42, help="véletlenmag (alapérték: 42)")
    generate.add_argument("--out", default="data/generated", help="célmappa")
    generate.add_argument(
        "--with-defects", action="store_true", help="piszkos másolat is, beoltott hibákkal"
    )
    generate.set_defaults(func=_generate)

    validate = commands.add_parser("validate", help="adatminőség-ellenőrzés (nyers réteg)")
    validate.add_argument("path", help="futási mappa vagy .duckdb fájl")
    validate.add_argument("--report", help="a Markdown-jelentés fájlba írása")
    validate.set_defaults(func=_validate)

    report = commands.add_parser(
        "report", help="Net Revenue Check PDF-riport (német és magyar, ADR 0014/0016)"
    )
    report.add_argument("path", help="futási mappa vagy .duckdb fájl (betöltött core réteggel)")
    report.add_argument("--client", required=True, help="az ügyfél neve a fedőlapon")
    report.add_argument("--lang", choices=["de", "hu", "all"], default="all", help="nyelv")
    report.add_argument("--out", default=".", help="célmappa")
    report.add_argument("--label", help="az adatállomány megnevezése a fedőlapon")
    report.add_argument("--run-id", help="futásazonosító a visszakövethetőséghez")
    report.add_argument("--date", help="a riport dátuma (ÉÉÉÉ-HH-NN, alapérték: ma)")
    report.add_argument("--approved-by", help="a jóváhagyó neve; nélküle a riport tervezet")
    report.add_argument(
        "--kind",
        choices=["premium", "detail", "all"],
        default="all",
        help="prémium fekvő riport, részletes álló melléklet vagy mindkettő",
    )
    report.add_argument(
        "--synthetic", action="store_true", help="szintetikus demóadat jelölése a riportban"
    )
    report.set_defaults(func=_report)

    pulse = commands.add_parser("pulse", help="Commercial Pulse havi riport (ADR 0018)")
    pulse.add_argument("path", help="futási mappa vagy .duckdb fájl (betöltött core réteggel)")
    pulse.add_argument("--client", required=True, help="az ügyfél neve a fedőlapon")
    pulse.add_argument("--month", help="tárgyhónap ÉÉÉÉ-HH (alapérték: a legutolsó)")
    pulse.add_argument("--lang", choices=["de", "hu", "all"], default="all", help="nyelv")
    pulse.add_argument("--out", default=".", help="célmappa")
    pulse.add_argument("--label", help="az adatállomány megnevezése")
    pulse.add_argument("--run-id", help="futásazonosító")
    pulse.add_argument("--date", help="a riport dátuma (ÉÉÉÉ-HH-NN, alapérték: ma)")
    pulse.add_argument("--approved-by", help="a jóváhagyó neve; nélküle a riport tervezet")
    pulse.add_argument("--synthetic", action="store_true", help="szintetikus demóadat jelölése")
    pulse.set_defaults(func=_pulse)

    powerbi = commands.add_parser(
        "powerbi-export", help="Power BI-próba (T13): Parquet, CSV, M-szkriptek, kontrollösszegek"
    )
    powerbi.add_argument("run", help="futási mappa (cri generate) vagy .duckdb fájl")
    powerbi.add_argument("--out", default="data/generated/powerbi-spike", help="célmappa")
    powerbi.set_defaults(func=_powerbi_export)

    demo = commands.add_parser(
        "frontend-demo", help="szintetikus demóadat a webes felülethez (JSON, a motorból)"
    )
    demo.add_argument("--out", default="frontend/src/data/demo", help="célmappa")
    demo.add_argument(
        "--pdf-out",
        default="frontend/public/demo",
        help="a demó Net Revenue Check PDF-ek mappája (üres = nem készül PDF)",
    )
    demo.set_defaults(func=_frontend_demo)

    bi = commands.add_parser(
        "bi-export", help="BI-táblák (Parquet) a legutóbbi hibátlan feltöltésből, a Metabase-hez"
    )
    bi.add_argument("--workspace", default="workspace", help="munkaterület mappája")
    bi.add_argument("--upload", help="feltöltés azonosítója (alapértelmezés: a legutóbbi hibátlan)")
    bi.set_defaults(func=_bi_export)

    serve = commands.add_parser("serve", help="a motor HTTP-API-ja a webes felülethez (helyi)")
    serve.add_argument("--host", default="127.0.0.1", help="cím (alapértelmezés: csak helyi)")
    serve.add_argument("--port", type=int, default=8000, help="port")
    serve.add_argument("--workspace", default="workspace", help="munkaterület mappája")
    serve.set_defaults(func=_serve)

    learn = commands.add_parser("learn", help="Learning Mode")
    learn_commands = learn.add_subparsers(dest="learn_command", required=True)
    learn_check = learn_commands.add_parser("check", help="válasz ellenőrzése")
    learn_check.add_argument("lesson", help="lecke azonosítója, pl. L01")
    learn_check.add_argument("answer", help="a válasz SQL-fájlja")
    learn_check.add_argument(
        "--no-progress", action="store_true", help="ne frissítse a progress.yaml-t"
    )
    learn_check.set_defaults(func=_learn_check)
    learn_build = learn_commands.add_parser("build", help="notebookok generálása a leckékből")
    learn_build.set_defaults(func=_learn_build)
    learn_hint = learn_commands.add_parser("hint", help="tipp kérése")
    learn_hint.add_argument("lesson", help="lecke azonosítója, pl. L01")
    learn_hint.add_argument("--level", type=int, default=1, help="1 = irány, 3 = részlet")
    learn_hint.set_defaults(func=_learn_hint)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point of the ``cri`` command."""
    args = _parser().parse_args(argv)
    try:
        return int(args.func(args))
    except FileNotFoundError as error:
        print(f"Hiba: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
