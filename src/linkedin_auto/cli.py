"""CLI entry point for linkedin-auto."""

import click

from linkedin_auto.config import load_config
from linkedin_auto.ingest.classifier import CareerClassifier
from linkedin_auto.ingest.pipeline import IngestionPipeline
from linkedin_auto.browser.driver import LinkedInDriver
from linkedin_auto.browser.profile_writer import ProfileWriter
from linkedin_auto.llm.client import OllamaClient
from linkedin_auto.llm.section_generator import SectionGenerator
from linkedin_auto.tips.scraper import TipScraper
from linkedin_auto.tips.tip_processor import TipProcessor
from linkedin_auto.tips.tip_manager import TipManager
from linkedin_auto.vectorstore.indexes import IndexRegistry


def _build_tip_manager(config) -> TipManager:
    """Wire up the tip pipeline from config."""
    client = OllamaClient(host=config.ollama.host)
    registry = IndexRegistry(
        faiss_config=config.faiss,
        ollama_client=client,
        embedding_model=config.ollama.embedding_model,
    )
    registry.initialize()

    scraper = TipScraper(cache_dir="data/cache")
    processor = TipProcessor(llm_client=client, model_name=config.ollama.reasoning_model)
    return TipManager(
        scraper=scraper,
        processor=processor,
        vector_store=registry.tips,
    )


@click.group()
@click.option(
    "--config",
    "config_path",
    default="config.yaml",
    help="Path to config.yaml",
)
@click.pass_context
def main(ctx, config_path: str):
    """LinkedIn profile automation tool powered by local LLMs."""
    ctx.ensure_object(dict)
    ctx.obj["config"] = load_config(config_path)


@main.command()
@click.argument("paths", nargs=-1, required=True)
@click.pass_context
def ingest(ctx, paths: tuple[str, ...]):
    """Ingest career data from PDFs, images, URLs, or text files."""
    config = ctx.obj["config"]
    client = OllamaClient(host=config.ollama.host)
    registry = IndexRegistry(
        faiss_config=config.faiss,
        ollama_client=client,
        embedding_model=config.ollama.embedding_model,
    )
    registry.initialize()

    classifier = CareerClassifier(client=client, model=config.ollama.reasoning_model)
    pipeline = IngestionPipeline(
        client=client,
        classifier=classifier,
        vector_store=registry.career_data,
        vision_model=config.ollama.vision_model,
    )

    click.echo(f"Ingesting {len(paths)} source(s)...")
    all_chunks = pipeline.ingest_many(list(paths))

    # Print summary grouped by section
    section_counts: dict[str, int] = {}
    for chunk in all_chunks:
        section_counts[chunk.section.value] = section_counts.get(chunk.section.value, 0) + 1

    click.echo(f"\nDone. {len(all_chunks)} chunks classified and stored:")
    for section, count in sorted(section_counts.items()):
        click.echo(f"  {section}: {count}")
    click.echo(f"  Total career vectors: {registry.career_data.total}")


@main.command("scrape-tips")
@click.argument("urls", nargs=-1)
@click.option("--refresh", is_flag=True, help="Re-scrape all registered tip sources")
@click.pass_context
def scrape_tips(ctx, urls: tuple[str, ...], refresh: bool):
    """Scrape LinkedIn tips from web URLs and store in vector database."""
    config = ctx.obj["config"]
    manager = _build_tip_manager(config)

    if refresh:
        click.echo("Refreshing all tip sources...")
        total = manager.refresh_all()
        click.echo(f"Done. {total} tips re-indexed from {len(manager.list_sources())} source(s).")
    else:
        if not urls:
            click.echo("Error: provide at least one URL or use --refresh", err=True)
            raise SystemExit(1)
        for url in urls:
            click.echo(f"Scraping: {url}")
            count = manager.add_source(url)
            click.echo(f"  Extracted {count} tips")
        click.echo("Done.")


@main.command()
@click.option("--section", "-s", multiple=True, help="Only generate specific section(s)")
@click.pass_context
def preview(ctx, section: tuple[str, ...]):
    """Generate and preview proposed LinkedIn profile changes."""
    config = ctx.obj["config"]
    client = OllamaClient(host=config.ollama.host)
    registry = IndexRegistry(
        faiss_config=config.faiss,
        ollama_client=client,
        embedding_model=config.ollama.embedding_model,
    )
    registry.initialize()

    if registry.career_data.total == 0:
        click.echo("No career data ingested yet. Run 'linkedin-auto ingest' first.")
        raise SystemExit(1)

    generator = SectionGenerator(
        client=client,
        model=config.ollama.reasoning_model,
        career_store=registry.career_data,
        tips_store=registry.tips,
    )

    click.echo("Generating preview...\n")

    if section:
        from linkedin_auto.schema.models import LinkedInSection
        sections = []
        for s in section:
            try:
                sections.append(LinkedInSection(s.lower()))
            except ValueError:
                click.echo(f"Unknown section: {s}", err=True)
                raise SystemExit(1)
        results = [r for s in sections if (r := generator.generate(s))]
    else:
        results = generator.generate_all()

    if not results:
        click.echo("No content generated. Make sure career data is ingested.")
        return

    for gen in results:
        click.echo(f"{'=' * 60}")
        click.echo(f"  {gen.section.value.upper()}")
        click.echo(f"  ({gen.career_chunks_used} career chunks + {gen.tips_used} tips used)")
        click.echo(f"{'=' * 60}")
        click.echo(gen.content)
        click.echo()


@main.command()
@click.option("--section", "-s", multiple=True, help="Only apply specific section(s)")
@click.pass_context
def apply(ctx, section: tuple[str, ...]):
    """Generate content, open LinkedIn in browser, and apply with human approval."""
    config = ctx.obj["config"]
    client = OllamaClient(host=config.ollama.host)
    registry = IndexRegistry(
        faiss_config=config.faiss,
        ollama_client=client,
        embedding_model=config.ollama.embedding_model,
    )
    registry.initialize()

    if registry.career_data.total == 0:
        click.echo("No career data ingested yet. Run 'linkedin-auto ingest' first.")
        raise SystemExit(1)

    # 1. Generate content
    generator = SectionGenerator(
        client=client,
        model=config.ollama.reasoning_model,
        career_store=registry.career_data,
        tips_store=registry.tips,
    )

    click.echo("Generating section content...")
    if section:
        from linkedin_auto.schema.models import LinkedInSection
        targets = []
        for s in section:
            try:
                targets.append(LinkedInSection(s.lower()))
            except ValueError:
                click.echo(f"Unknown section: {s}", err=True)
                raise SystemExit(1)
        generated = [r for s in targets if (r := generator.generate(s))]
    else:
        generated = generator.generate_all()

    if not generated:
        click.echo("No content generated. Make sure career data is ingested.")
        return

    click.echo(f"Generated content for {len(generated)} section(s).\n")

    # 2. Launch browser and log in
    driver = LinkedInDriver(headless=False)
    try:
        driver.start()

        # Check if already logged in by navigating to profile
        driver.navigate_to_profile(config.linkedin.profile_url)
        if not driver.is_logged_in():
            click.echo("Not logged in to LinkedIn.")
            driver.login_interactive()
            driver.navigate_to_profile(config.linkedin.profile_url)

        click.echo(f"On profile: {config.linkedin.profile_url}\n")

        # 3. Apply sections with human approval
        writer = ProfileWriter(driver.page)
        results = writer.apply_sections(generated)

        # 4. Summary
        click.echo(f"\n{'=' * 60}")
        click.echo("  SUMMARY")
        click.echo(f"{'=' * 60}")
        for section_name, status in results.items():
            click.echo(f"  {section_name}: {status}")

    finally:
        click.echo("\nClosing browser...")
        driver.close()


@main.command()
@click.pass_context
def status(ctx):
    """Show current state: indexed career data, tips, pending changes."""
    config = ctx.obj["config"]
    click.echo("Status:")
    click.echo(f"  Ollama host: {config.ollama.host}")
    click.echo(f"  Reasoning model: {config.ollama.reasoning_model}")
    click.echo(f"  Profile URL: {config.linkedin.profile_url}")
    click.echo(f"  Tip sources (config): {len(config.tip_sources)}")

    # Show vector store stats if available
    try:
        client = OllamaClient(host=config.ollama.host)
        registry = IndexRegistry(
            faiss_config=config.faiss,
            ollama_client=client,
            embedding_model=config.ollama.embedding_model,
        )
        registry.initialize()
        click.echo(f"  Career vectors: {registry.career_data.total}")
        click.echo(f"  Tip vectors: {registry.tips.total}")
    except Exception:
        click.echo("  Vector stores: not initialized")
