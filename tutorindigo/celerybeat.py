"""
Tutor plugin ``finishingx_celerybeat``: one Celery beat ("lms-beat") for the LMS.

Open edX defines periodic tasks in ``CELERYBEAT_SCHEDULE`` but Tutor runs no beat
process, so they never start. The Compliance Dashboard (``training_compliance`` in
FinishingX/customized-plugins) needs one: beat sends
``training_compliance.tasks.schedule_nightly`` every few minutes, which queues each
site's nightly sync (LMS <-> dashboard enrolments, new users, completions,
re-certification, notifications) once it is past
``TRAINING_COMPLIANCE["NIGHTLY_HOUR"]`` (03:00 Europe/Berlin). A run missed while beat
was down is caught up.

Beat only *sends* tasks:

- ``tutor local``: the existing ``lms-worker`` executes them (the service is added
  next to the workers, with the production settings).
- ``tutor dev``: there is no worker; the development settings run Celery tasks
  eagerly (``CELERY_ALWAYS_EAGER``), so the task runs inside the beat container.

It is a separate plugin from ``indigo`` (same Python package), enabled on its own::

    pip install -e .                      # once, registers the entry point
    tutor plugins enable finishingx_celerybeat
    tutor config save
    tutor local start -d lms-beat         # or: tutor dev start -d lms-beat

Check it: ``tutor local logs -f lms-beat`` shows
``Scheduler: Sending due task training-compliance-schedule-nightly`` every 10 minutes.

Run exactly ONE beat per platform: two beats would send every task twice. The
schedule state is kept in ``/openedx/data/celerybeat-schedule`` (the persistent
``data/lms`` volume). No pid file is written: a stale one left by a killed container
would stop beat from starting again.
"""

from tutor import hooks

hooks.Filters.ENV_PATCHES.add_items(
    [
        # tutor local: next to lms-worker / cms-worker (docker-compose.prod.yml),
        # same image and mounts
        (
            "local-docker-compose-prod-services",
            """
lms-beat:
  image: {{ DOCKER_IMAGE_OPENEDX }}
  environment:
    SERVICE_VARIANT: lms
    DJANGO_SETTINGS_MODULE: lms.envs.tutor.production
  command:
    - "celery"
    - "--app=lms.celery"
    - "beat"
    - "--loglevel=info"
    - "--schedule=/openedx/data/celerybeat-schedule"
    - "--pidfile="
  restart: unless-stopped
  volumes:
    - ../apps/openedx/settings/lms:/openedx/edx-platform/lms/envs/tutor:ro
    - ../apps/openedx/settings/cms:/openedx/edx-platform/cms/envs/tutor:ro
    - ../apps/openedx/config:/openedx/config:ro
    - ../../data/lms:/openedx/data
    {%- for mount in iter_mounts(MOUNTS, "openedx", "lms-worker") %}
    - {{ mount }}
    {%- endfor %}
  depends_on:
    - lms
""",
        ),
        # tutor dev: development image and settings (tasks run eagerly here)
        (
            "local-docker-compose-dev-services",
            """
lms-beat:
  <<: *openedx-service
  environment:
    SERVICE_VARIANT: lms
    DJANGO_SETTINGS_MODULE: lms.envs.tutor.development
  command:
    - "celery"
    - "--app=lms.celery"
    - "beat"
    - "--loglevel=info"
    - "--schedule=/openedx/data/celerybeat-schedule"
    - "--pidfile="
  restart: unless-stopped
  volumes:
    - ../build/openedx/themes:/openedx/themes
    - ../apps/openedx/settings/lms:/openedx/edx-platform/lms/envs/tutor:ro
    - ../apps/openedx/settings/cms:/openedx/edx-platform/cms/envs/tutor:ro
    - ../apps/openedx/config:/openedx/config:ro
    - ../../data/lms:/openedx/data
    {%- for mount in iter_mounts(MOUNTS, "openedx", "lms") %}
    - {{ mount }}
    {%- endfor %}
  depends_on:
    - lms
""",
        ),
    ]
)
