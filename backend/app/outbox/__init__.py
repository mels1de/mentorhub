"""Transactional outbox: events are rows written in the same transaction as the change that
caused them, so they exist exactly when the change does. A relay publishes them to the broker
afterwards; if the broker is down they wait, they are not lost."""
