## Implementation

Guidelines for writing good code for a developer:

1. Choose clean code over clever code.
2. Write object oriented code as much as possible.
3. Keep function sizes small, ideally 10 lines.
4. Try and keep files between 100 and 300 lines.
5. Don't keep too many files in a folder or module. Try and keep it under 15.
6. Avoid abbreviations.
7. Use standard API as much as possible.
8. Reuse. Write as little code as possible.
9. Use Frappe UI, espresso design system for UI styling.
10. Always write tests, and make sure they work.
11. Build the minimum working app, then iterate towards your goals.
12. Keep the verbosity less in new changes (inline comments, docstrings etc).
     Explain only what's absolutely needed in inline comments.
     Actual changes explanation can be part of commit message.

## DocType

* Use section breaks, column breaks and tab breaks to create user-friendly DocType forms.

## Skills

Always load frappe-app-dev skills before any implementation

## Planning

For creating specs use tracer bullet approach.

Use Tracer bullets comes from the Pragmatic Programmer. When building systems, you want to write code that gets you feedback as quickly as possible. Tracer bullets are small slices of functionality that go through all layers of the system, allowing you to test and validate your approach early. This helps in identifying potential issues and ensures that the overall architecture is sound before investing significant time in development.

Create specs in `specs/`. Maintain a PROGRESS.md file to track progress of implementation phases.

## Commit / PR

* Always use conventional commits
* Don't add yourself as a contributor or any text that references you
* Reconcile the specs after implementation

## Testing

Use agent-browser to test e2e

## Credentials

The site is comstruct.localhost:8010 (Administrator/frappeadmin)

## Feature Documentation

For every feature implementation you work on, create a folder for it inside /docs. Then create an md file for that feature and document what the feature is about. The documentation should start with a guide section that instructs the user on steps to follow inorder to use the feature. You should include test accounts and credentials for each flow. For credentials, include the email or username and password. You should also take screenshots and save them in the feature folder's screensshots directory