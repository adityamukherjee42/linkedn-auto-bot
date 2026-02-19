"""Centralized CSS/XPath selectors for LinkedIn profile DOM elements.

LinkedIn's DOM changes frequently. Keep all selectors here so they're
easy to update in one place when LinkedIn updates their markup.
"""

# ---------------------------------------------------------------------------
# Profile page — section containers
# ---------------------------------------------------------------------------

# The edit (pencil) button for each major section
SECTION_EDIT_BUTTONS = {
    "about": 'section:has(#about) button.inline-show-more-text__button, section:has(#about) [aria-label*="Edit"]',
    "experience": 'section:has(#experience) [aria-label*="Edit"], #experience ~ .pvs-list__container [aria-label*="Edit"]',
    "education": 'section:has(#education) [aria-label*="Edit"], #education ~ .pvs-list__container [aria-label*="Edit"]',
    "skills": 'section:has(#skills) [aria-label*="Edit"]',
    "certifications": 'section:has(#certifications) [aria-label*="Edit"], section:has(#licenses_and_certifications) [aria-label*="Edit"]',
    "projects": 'section:has(#projects) [aria-label*="Edit"]',
    "achievements": 'section:has(#honors_and_awards) [aria-label*="Edit"]',
}

# The top-level edit button on profile (for headline/about)
PROFILE_EDIT_BUTTON = 'button[aria-label*="Edit intro"], .pv-top-card--edit'

# ---------------------------------------------------------------------------
# Edit modal / form elements
# ---------------------------------------------------------------------------

# The text area inside an edit modal — LinkedIn uses many variants
MODAL_TEXTAREA_SELECTORS = [
    'div[role="dialog"] textarea',
    'div[role="dialog"] [contenteditable="true"]',
    '.artdeco-modal textarea',
    '.artdeco-modal [contenteditable="true"]',
    'div[role="dialog"] .ql-editor',
    '.artdeco-modal .ql-editor',
    'div[role="dialog"] [role="textbox"]',
    '.artdeco-modal [role="textbox"]',
    'div[role="dialog"] input[type="text"]',
    '.text-editor [contenteditable="true"]',
]

# Save button in edit modals
MODAL_SAVE_BUTTON = 'div[role="dialog"] button[aria-label*="Save"], .artdeco-modal button.artdeco-button--primary, div[role="dialog"] button.artdeco-button--primary'

# Close/cancel button
MODAL_CLOSE_BUTTON = 'div[role="dialog"] button[aria-label="Dismiss"], .artdeco-modal__dismiss'



SECTION_ANCHORS = {
    "headline": ".pv-top-card .text-heading-xlarge",
    "about": "#about",
    "experience": "#experience",
    "education": "#education",
    "skills": "#skills",
    "certifications": "#licenses_and_certifications, #certifications",
    "projects": "#projects",
    "achievements": "#honors_and_awards",
}
