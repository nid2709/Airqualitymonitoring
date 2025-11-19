# src/mqtt_helper.py
import json
import threading
import time
import paho.mqtt.client as mqtt

class MQTTHelper:
    def __init__(self, host='localhost', port=1883, client_id=None):
        self.host = host
        self.port = port
        self.client = mqtt.Client(client_id=client_id)
        self._callbacks = {}
        self._connected = False

        # optional: set last-will, username/password here if needed
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, rc):
        self._connected = True
        print("[MQTT] Connected with result code", rc)

    def _on_message(self, client, userdata, msg):
        topic = msg.topic
        payload = msg.payload.decode('utf-8')
        # dispatch to registered callbacks
        if topic in self._callbacks:
            try:
                data = json.loads(payload)
            except Exception:
                data = payload
            for cb in self._callbacks[topic]:
                cb(topic, data)

    def connect(self):
        self.client.connect(self.host, self.port, keepalive=60)
        # start network loop in background thread
        t = threading.Thread(target=self.client.loop_forever, daemon=True)
        t.start()
        # wait until connected (best-effort)
        time.sleep(0.5)

    def publish(self, topic, payload, retain=True, qos=0):
        if isinstance(payload, (dict, list)):
            payload = json.dumps(payload)
        self.client.publish(topic, payload, qos=qos, retain=retain)

    def subscribe(self, topic, callback):
        # callback(topic, payload)
        if topic not in self._callbacks:
            self._callbacks[topic] = []
            self.client.subscribe(topic)
        self._callbacks[topic].append(callback)

    def unsubscribe(self, topic):
        if topic in self._callbacks:
            del self._callbacks[topic]
            self.client.unsubscribe(topic)
