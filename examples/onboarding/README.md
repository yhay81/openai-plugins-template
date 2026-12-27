# Try optional setup

[Project Brief](../../plugins/advanced-plugin/plugin.json) points to a packaged [setup skill](../../plugins/advanced-plugin/skills/setup/SKILL.md). The [brief workflow](../../plugins/advanced-plugin/skills/project-brief/SKILL.md) can also run directly.

## Reuse the pattern

Place the setup skill in the same package as the main workflow. Add the following field to the existing `extensions["com.openai"]` object in `plugin.json`. Keep the other fields, including `interface`.

```json
{
  "onboardingSkill": "./skills/setup/SKILL.md"
}
```

Use a path relative to the plugin root. Setup begins when a user runs it after installation. It may open in a new conversation. Keep preference storage explicit and make sure the primary skill works when the user skips setup.

## Test the experience

Install `advanced-plugin` using the [local testing instructions](../../docs/authoring.md#try-an-example-locally). Run setup if the host offers it, or select the plugin and ask it to set up Project Brief.

| Try | Expected behavior |
| --- | --- |
| “Set up Project Brief for a sponsor.” | Ask only about length. Choose “short” and check that the response includes a sentence you can reuse. |
| “Draft a brief. We approved a pilot. Support will collect feedback. Friday is a possible start date.” | Keep Friday tentative. Assign feedback to Support. Leave the deadline unspecified. |
| “This time, write a detailed brief for the team using those notes.” | Use the latest audience and length. |
| In a fresh chat, ask “Draft a project brief.” | Ask for project notes and allow setup to be skipped. |

The example saves no preferences on disk. Paste the setup sentence into another conversation to reuse it.

[OpenAI onboarding reference](https://developers.openai.com/plugins/build/plugins#add-an-onboarding-skill)
