# Not 4.1 to 4.3: their Kafka reader can crash on the first start after a failed batch
# (https://issues.apache.org/jira/browse/SPARK-57438).
FROM apache/spark:4.0.2-python3
USER root
RUN pip install --no-cache-dir cassandra-driver==3.30.1 \
 && mkdir /checkpoints && chown spark /checkpoints

# The Kafka connector for Spark, fetched at build time so starting needs no download.
ARG MAVEN=https://repo1.maven.org/maven2
ADD --chmod=644 \
  $MAVEN/org/apache/spark/spark-sql-kafka-0-10_2.13/4.0.2/spark-sql-kafka-0-10_2.13-4.0.2.jar \
  $MAVEN/org/apache/spark/spark-token-provider-kafka-0-10_2.13/4.0.2/spark-token-provider-kafka-0-10_2.13-4.0.2.jar \
  $MAVEN/org/apache/kafka/kafka-clients/3.9.1/kafka-clients-3.9.1.jar \
  $MAVEN/org/apache/commons/commons-pool2/2.12.0/commons-pool2-2.12.0.jar \
  /opt/spark/jars/

USER spark
WORKDIR /app
COPY demand.py sink.py job.py /app/
CMD ["/opt/spark/bin/spark-submit", "--master", "local[2]", "/app/job.py"]
