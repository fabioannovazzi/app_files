# Configura Studio Archive

Start this first course in the current Codex chat. Retrieve the installed
outline in the learner's language:

```text
python scripts/local_courses.py show --workflow set-up-studio-archive --language it
```

1. In your first response, explain what Studio Archive is and how it works.
   Use the outline's `what` and `how` sections in plain language and give its
   Studio Bianchi example. Describe a parent studio folder and its two client
   folders. Explain which level to select and why. Ask the learner to tell you
   when they are ready to choose their own studio folder. End this turn before
   invoking a folder chooser. A request to start this course is permission to
   teach the first part.
2. After the learner says they are ready, read the installed
   [Studio Archive skill](../../studio-archive/SKILL.md). Check the current
   archive configuration with the read-only status tool. If an archive is
   connected, give the learner the choice to verify that existing connection
   or choose another folder. Use an already expressed choice. Selecting a new
   folder changes the default for future chats. When the choice is to connect
   or change the folder, tell the learner that the native chooser will open
   and call `setup_studio_archive`. The learner chooses the actual main folder
   containing the firm's existing client folders. Follow the owning skill for
   cancellation and access failures.
3. Verify the result with `studio_archive_status`. Report the observed number
   of client folders when discovery is complete. If discovery is incomplete,
   describe the available count and any access issue. Close the lesson once
   the learner can identify the parent folder and the connection is verified.

If local chooser tools are unavailable, explain the setup and where to continue
in Codex Desktop. A cancellation or unavailable connection leaves setup pending.
This course does not launch document search, create sample clients, or record
a prepared workflow exercise. An explicit request to set up the archive without
a lesson follows the ordinary Studio Archive route.
