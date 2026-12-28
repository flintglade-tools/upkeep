# Upkeep

Installs plugins that have stopped being updated on the current version of the software they belong to, and records what breaks.

**Moodle.** `moodle/plugins.json` lists plugins from the Moodle Marketplace whose newest supported version is older than Moodle 5.3. For each one, the workflow clones its repository, installs it on a clean Moodle 5.3, loads its settings and classes, checks its files with `php -l`, and looks for calls to functions that Moodle no longer has. The [results](moodle/results.csv) use these words:

- **loads**: it installs, and its settings and classes load without errors.
- **loads, old calls**: the same, but some code names a function that Moodle 5.3 doesn't have. Often that code only runs on old versions, so it may be harmless.
- **installs, a file fails**: it installs, but loading one of its files causes a fatal error. This can be harmless when the file is only for older versions.
- **fails to install**: Moodle 5.3 stops with an error while installing it.
- **needs another plugin**: it depends on something that couldn't be installed with it.
- **not checked**: the repository is missing, or it's a type of plugin Moodle 5.3 no longer has.

A plugin that loads may still have faults that only show in use. The check reads each plugin's repository, so a project that adds files only to its release zip can fail here and work for its users.

**WordPress.** `wordpress/plugins.json` lists plugins with 2,000 or more installations that have not been updated for a year. The workflow activates each one on the current WordPress, opens the front page, the editor and the plugin's own admin pages, and records fatal errors. Problems in a plugin's JavaScript are not covered.

Run either workflow from the Actions tab. Each job uploads its results as JSON, one plugin per line.

Maintained by [Flintglade](https://flintglade.com/). If a result about your plugin is wrong, please open an issue.
