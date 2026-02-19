"""Write generated content to LinkedIn profile sections with human approval."""

import logging

import click
from playwright.sync_api import Page

from linkedin_auto.browser.selectors import (
    MODAL_SAVE_BUTTON,
    MODAL_TEXTAREA_SELECTORS,
    SECTION_ANCHORS,
    SECTION_EDIT_BUTTONS,
    PROFILE_EDIT_BUTTON,
)
from linkedin_auto.schema.models import GeneratedSection

logger = logging.getLogger(__name__)


class ProfileWriter:
    """Applies generated content to LinkedIn with human-in-the-loop approval."""

    def __init__(self, page: Page):
        self._page = page

    def apply_sections(self, sections: list[GeneratedSection]) -> dict[str, str]:
        """Apply each generated section, waiting for user approval after each.

        Returns a dict of {section_name: status} where status is
        'applied', 'skipped', or 'quit'.
        """
        results: dict[str, str] = {}

        for i, gen in enumerate(sections, 1):
            section_name = gen.section.value
            click.echo(f"\n{'=' * 60}")
            click.echo(f"  Section {i}/{len(sections)}: {section_name.upper()}")
            click.echo(f"{'=' * 60}")
            click.echo(f"\nGenerated content:\n")
            click.echo(gen.content)
            click.echo()

            # Scroll to the section on the page
            self._scroll_to_section(section_name)

            # Ask user what to do
            choice = self._prompt_user(section_name)

            if choice == "q":
                click.echo("Quitting. Remaining sections skipped.")
                for remaining in sections[i:]:
                    results[remaining.section.value] = "skipped"
                results[section_name] = "skipped"
                break
            elif choice == "s":
                click.echo(f"Skipped {section_name}.")
                results[section_name] = "skipped"
                continue
            elif choice == "e":
                # User wants to manually edit in the browser
                self._open_section_editor(section_name)
                self._fill_content(gen.content)
                click.echo(f"\nContent pasted into {section_name} editor.")
                click.echo("Review and edit in the browser as needed.")
                save = input(">> Press Enter to save, or type 'skip' to cancel: ").strip()
                if save.lower() == "skip":
                    self._close_modal()
                    results[section_name] = "skipped"
                else:
                    self._click_save()
                    results[section_name] = "applied"
                    click.echo(f"{section_name} saved.")
            elif choice == "a":
                # Auto: open editor, paste, save
                self._open_section_editor(section_name)
                self._fill_content(gen.content)
                self._click_save()
                results[section_name] = "applied"
                click.echo(f"{section_name} applied.")

        return results

    def _prompt_user(self, section_name: str) -> str:
        """Ask the user how to handle this section."""
        while True:
            click.echo("Options:")
            click.echo("  [e] Edit — open editor, paste content, let me review before saving")
            click.echo("  [a] Apply — paste and save automatically")
            click.echo("  [s] Skip — skip this section")
            click.echo("  [q] Quit — stop processing remaining sections")
            choice = input(">> Choose [e/a/s/q]: ").strip().lower()
            if choice in ("e", "a", "s", "q"):
                return choice
            click.echo("Invalid choice. Try again.")

    def _scroll_to_section(self, section_name: str) -> None:
        """Scroll the profile page to make the target section visible."""
        anchor = SECTION_ANCHORS.get(section_name)
        if not anchor:
            return

        # Try each selector (some sections have multiple possible anchors)
        for selector in anchor.split(","):
            selector = selector.strip()
            element = self._page.query_selector(selector)
            if element:
                element.scroll_into_view_if_needed()
                self._page.wait_for_timeout(1000)
                logger.info("Scrolled to %s", section_name)
                return

        logger.warning("Could not find anchor for section '%s'", section_name)

    def _open_section_editor(self, section_name: str) -> None:
        """Click the edit button for a given section."""
        # Headline uses the profile-level edit button
        if section_name == "headline":
            self._try_click(PROFILE_EDIT_BUTTON)
            return

        # About section — try the section-specific edit button first
        selector = SECTION_EDIT_BUTTONS.get(section_name)
        if selector:
            if self._try_click(selector):
                return

        # Fallback: try the generic profile edit button
        logger.warning("Section edit button not found for '%s', trying profile edit", section_name)
        self._try_click(PROFILE_EDIT_BUTTON)

    def _try_click(self, selector: str) -> bool:
        """Try clicking the first matching element. Returns True if clicked."""
        for sel in selector.split(","):
            sel = sel.strip()
            element = self._page.query_selector(sel)
            if element:
                element.click()
                self._page.wait_for_timeout(2000)
                logger.info("Clicked: %s", sel)
                return True
        logger.warning("No element found for selector: %s", selector)
        return False

    def _fill_content(self, content: str) -> None:
        """Fill the modal's text area with generated content."""
        self._page.wait_for_timeout(1500)

        # Try each selector to find the text input
        textarea = None
        for selector in MODAL_TEXTAREA_SELECTORS:
            textarea = self._page.query_selector(selector)
            if textarea:
                logger.info("Found editor with selector: %s", selector)
                break

        if textarea:
            textarea.click()
            self._page.wait_for_timeout(300)
            self._page.keyboard.press("Control+A")
            self._page.wait_for_timeout(300)
            self._page.keyboard.type(content, delay=10)
            logger.info("Content typed into editor")
        else:
            # Fallback: copy to clipboard so user can Ctrl+V
            logger.warning("No textarea found via selectors, using clipboard fallback")
            self._copy_to_clipboard(content)
            click.echo("Content copied to clipboard. Click into the text field and press Ctrl+V to paste.")
            input(">> Press Enter after pasting...")

    def _copy_to_clipboard(self, text: str) -> None:
        """Copy text to the system clipboard via the browser."""
        # Use Playwright to set clipboard contents via the page context
        self._page.evaluate(
            """(text) => navigator.clipboard.writeText(text)""",
            text,
        )

    def _click_save(self) -> None:
        """Click the save button in the edit modal."""
        self._page.wait_for_timeout(500)
        if self._try_click(MODAL_SAVE_BUTTON):
            self._page.wait_for_timeout(3000)
            logger.info("Save clicked")
        else:
            click.echo("Could not find the save button. Please save manually.")
            input(">> Press Enter after saving manually...")

    def _close_modal(self) -> None:
        """Close the edit modal without saving."""
        from linkedin_auto.browser.selectors import MODAL_CLOSE_BUTTON
        self._try_click(MODAL_CLOSE_BUTTON)
        self._page.wait_for_timeout(1000)
