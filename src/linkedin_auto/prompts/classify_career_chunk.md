You are a career data classifier. Analyze the following text and determine which LinkedIn profile section(s) it belongs to.

Sections: headline, about, experience, education, skills, certifications, projects, achievements.

Career text:
---
{text}
---

Respond in JSON format:
```json
{{
  "section": "<primary section>",
  "confidence": <0.0-1.0>,
  "summary": "<one sentence explaining how this text maps to the section>"
}}
```
