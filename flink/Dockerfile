# 버전 선택 근거: docs/decisions/0004-component-versions.md
# Flink 2.3.0 이미지는 Ubuntu 24.04라 기본 python3가 3.12이고, PyFlink 2.3.0 지원 범위(3.9~3.12)에 맞는다.
FROM flink:2.3.0-scala_2.12-java17

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/pyflink \
    && /opt/pyflink/bin/pip install --no-cache-dir apache-flink==2.3.0
RUN curl -fsSL -o /opt/flink/lib/flink-sql-connector-kafka-5.1.0-2.3.jar \
    https://repo1.maven.org/maven2/org/apache/flink/flink-sql-connector-kafka/5.1.0-2.3/flink-sql-connector-kafka-5.1.0-2.3.jar \
    && mkdir -p /opt/flink/checkpoints \
    && chown flink:flink /opt/flink/checkpoints

ENV PATH="/opt/pyflink/bin:$PATH"
COPY --chown=flink:flink pipeline/trip_logic.py /opt/job/pipeline/trip_logic.py
COPY --chown=flink:flink flink/jobs /opt/job/jobs
USER flink
