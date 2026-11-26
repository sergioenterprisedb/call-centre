FROM debian:12

RUN apt-get update -y && apt-get install -y curl

# The token is only needed while building: it is used to register the EDB apt repositories.
ARG EDB_SUBSCRIPTION_TOKEN=""

RUN curl -1sLf "https://downloads.enterprisedb.com/${EDB_SUBSCRIPTION_TOKEN}/enterprise/setup.deb.sh" | bash
RUN curl -1sLf "https://downloads.enterprisedb.com/${EDB_SUBSCRIPTION_TOKEN}/postgres_distributed/setup.deb.sh" | bash

# Postgres Extended 17 is installed one minor release behind the newest on purpose, so the Patching tab
# has a real minor update to roll out (17.x -> newest 17.y, same binaries path). Postgres 18 is installed
# next to it: the major upgrade runs `pgd node upgrade` (a pg_upgrade wrapper), which needs both binary sets.
ARG PGE17_VERSION="17.11-2.bookworm"
# PGD 6.5.1 requires Postgres Extended >= 17.12 (the newest 17.x), which would leave no minor to patch to, so PGD stays on 6.5.0.
ARG PGD_VERSION="4:6.5.0-1.bookworm"
RUN apt-get update -y && apt-get install -y \
      edb-postgresextended-17=0:${PGE17_VERSION} edb-postgresextended-client-17=0:${PGE17_VERSION} edb-postgresextended-libpq5-17=0:${PGE17_VERSION} \
      edb-pgd6-expanded-pgextended17=${PGD_VERSION} \
      edb-postgresextended-18 edb-pgd6-expanded-pgextended18=${PGD_VERSION}
# AIDB (models, knowledge bases and agents inside Postgres) for both majors; it pulls pgvector in. Loaded through shared_preload_libraries.
RUN apt-get install -y edb-postgresextended-17-aidb edb-postgresextended-18-aidb
# jq, ping and openssl (TDE key wrapping); iproute2 for latency experiments; procps for `ps`
RUN apt-get install -y jq iputils-ping openssl iproute2 procps

RUN mkdir -p /var/lib/postgresql
COPY ./docker-entrypoint.sh ./docker-node-init.sh ./docker-node-join.sh ./docker-node-part.sh ./docker-node-reset.sh ./docker-node-upgrade.sh ./docker-node-minor.sh ./docker-node-tde-check.sh ./docker-node-aidb.sh ./docker-pgd-lib.sh /var/lib/postgresql/
RUN chmod +x /var/lib/postgresql/*.sh && chown -R postgres:postgres /var/lib/postgresql

RUN mkdir -p /etc/edb/pgd-cli && chown -R postgres:postgres /etc/edb/pgd-cli

ENV PATH="/usr/lib/edb-pge/17/bin:${PATH}"
ENV PGDATA="/var/lib/edb-pge/17/data"

# The volume is the /var/lib/edb-pge parent, not 17/data: after a major upgrade 17/data and 18/data live
# side by side in the same volume.
RUN mkdir -p /var/lib/edb-pge/17/data /var/lib/edb-pge/18/data && chown -R postgres:postgres /var/lib/edb-pge
VOLUME /var/lib/edb-pge

USER postgres
WORKDIR /var/lib/postgresql
CMD ["/var/lib/postgresql/docker-entrypoint.sh"]
