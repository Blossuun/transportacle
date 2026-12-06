"""bus.raw.location을 읽어 차량별 편 시작·정류장 통과·사라짐 이벤트를 bus.trip.events로 내보낸다.

판단 규칙은 pipeline/trip_logic.py에 있고, 이 파일은 Flink의 키별 상태와 이벤트 시간 타이머로 감싸기만 한다.
"""
import json
import os

import trip_logic
from pyflink.common import Duration, Types, WatermarkStrategy
from pyflink.common.serialization import SimpleStringSchema
from pyflink.common.watermark_strategy import TimestampAssigner
from pyflink.datastream import KeyedProcessFunction, RuntimeContext, StreamExecutionEnvironment
from pyflink.datastream.connectors.kafka import (
    DeliveryGuarantee,
    KafkaOffsetsInitializer,
    KafkaRecordSerializationSchema,
    KafkaSink,
    KafkaSource,
)
from pyflink.datastream.state import ValueStateDescriptor

SOURCE_TOPIC = "bus.raw.location"
SINK_TOPIC = "bus.trip.events"


class ObservationTime(TimestampAssigner):
    def extract_timestamp(self, value, record_timestamp):
        return json.loads(value)["event_ms"]


def to_observations(value):
    for item in trip_logic.observations(json.loads(value)):
        yield json.dumps(item)


class VehicleTracker(KeyedProcessFunction):
    def open(self, runtime_context: RuntimeContext):
        self.state = runtime_context.get_state(ValueStateDescriptor("vehicle", Types.STRING()))

    def _load(self):
        raw = self.state.value()
        return json.loads(raw) if raw else None

    def process_element(self, value, ctx: "KeyedProcessFunction.Context"):
        obs = json.loads(value)
        if obs["veh_id"] == trip_logic.TICK:
            return
        state, events, timer = trip_logic.step(self._load(), obs)
        self.state.update(json.dumps(state))
        ctx.timer_service().register_event_time_timer(timer)
        for event in events:
            yield json.dumps(event, ensure_ascii=False)

    def on_timer(self, timestamp, ctx: "KeyedProcessFunction.OnTimerContext"):
        state, events = trip_logic.on_timer(self._load(), ctx.get_current_key(), timestamp)
        if events:
            self.state.update(json.dumps(state))
        for event in events:
            yield json.dumps(event, ensure_ascii=False)


def main():
    bootstrap = os.environ.get("KAFKA_BOOTSTRAP", "kafka:19092")
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(1)

    source = (
        KafkaSource.builder()
        .set_bootstrap_servers(bootstrap)
        .set_topics(SOURCE_TOPIC)
        .set_group_id("flink-trip-events")
        .set_starting_offsets(KafkaOffsetsInitializer.earliest())
        .set_value_only_deserializer(SimpleStringSchema())
        .build()
    )
    sink = (
        KafkaSink.builder()
        .set_bootstrap_servers(bootstrap)
        .set_record_serializer(
            KafkaRecordSerializationSchema.builder()
            .set_topic(SINK_TOPIC)
            .set_value_serialization_schema(SimpleStringSchema())
            .build()
        )
        .set_delivery_guarantee(DeliveryGuarantee.AT_LEAST_ONCE)
        .build()
    )
    watermarks = (
        WatermarkStrategy.for_bounded_out_of_orderness(Duration.of_millis(trip_logic.WATERMARK_DELAY_MS))
        .with_timestamp_assigner(ObservationTime())
    )

    (
        env.from_source(source, WatermarkStrategy.no_watermarks(), "raw-location")
        .flat_map(to_observations, output_type=Types.STRING())
        .assign_timestamps_and_watermarks(watermarks)
        .key_by(lambda value: json.loads(value)["veh_id"], key_type=Types.STRING())
        .process(VehicleTracker(), output_type=Types.STRING())
        .sink_to(sink)
    )
    env.execute("3103 trip events")


if __name__ == "__main__":
    main()
