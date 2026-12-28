#!/bin/sh
# Startet ein flüchtiges PostgreSQL für die Tests. Beenden: docker stop vitalboard-test-db
docker run -d --rm --name vitalboard-test-db --tmpfs /var/lib/postgresql \
  -e POSTGRES_PASSWORD=test -e POSTGRES_DB=vitalboard_test \
  -p 127.0.0.1:55432:5432 postgres:18-alpine -c fsync=off
until docker exec vitalboard-test-db pg_isready -q -h 127.0.0.1 -U postgres; do sleep 0.5; done
