"""DynamoDB storage.

Offers the small part of the PyMongo interface that SportSphere uses, so the
route files work unchanged. Lookups other than by id scan the whole table,
which is fine for a project-sized data set but not for a large one.
"""
import re
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import boto3
from boto3.dynamodb.conditions import Attr
from bson import ObjectId
from botocore.exceptions import ClientError
from pymongo.errors import DuplicateKeyError

# collection name -> (table name, partition key)
TABLES = {
    "users": ("SportSphereUsers", "user_id"),
    "events": ("SportSphereEvents", "event_id"),
    "bookings": ("SportSphereRegistrations", "registration_id"),
    "notifications": ("SportSphereNotifications", "notification_id"),
}
ID_FIELDS = {"user_id", "event_id", "organizer_id"}
DATE_FIELDS = {"created_at", "updated_at", "cancelled_at", "date", "event_date"}
# Extra items in the users table that keep each email address unique
EMAIL_PREFIX = "email#"


def _encode(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, float):
        return Decimal(str(value))
    return value


def _decode(field, value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if value is not None and field in ID_FIELDS:
        return ObjectId(value)
    if value is not None and field in DATE_FIELDS:
        return datetime.fromisoformat(value)
    return value


def _matches(doc, query):
    for field, want in query.items():
        if field == "$or":
            if not any(_matches(doc, part) for part in want):
                return False
            continue
        have = doc.get(field)
        if isinstance(want, dict):
            if "$gt" in want and not (have is not None and have > want["$gt"]):
                return False
            if "$gte" in want and not (have is not None and have >= want["$gte"]):
                return False
            if "$regex" in want:
                flags = re.IGNORECASE if "i" in want.get("$options", "") else 0
                if not re.search(want["$regex"], str(have or ""), flags):
                    return False
        elif have != want:
            return False
    return True


def _apply(doc, update):
    new = dict(doc)
    new.update(update.get("$set", {}))
    for field, amount in update.get("$inc", {}).items():
        new[field] = new.get(field, 0) + amount
    return new


def _condition_failed(exc):
    return exc.response["Error"]["Code"] in (
        "ConditionalCheckFailedException", "TransactionCanceledException")


class Cursor(list):
    def sort(self, field, direction=1):
        super().sort(key=lambda d: d[field], reverse=direction == -1)
        return self

    def limit(self, count):
        return Cursor(self[:count])


class Collection:
    def __init__(self, resource, name):
        table_name, self.key = TABLES[name]
        self.name = name
        self.table = resource.Table(table_name)

    def _to_item(self, doc, version):
        item = {k: _encode(v) for k, v in doc.items() if k != "_id"}
        item[self.key] = str(doc["_id"])
        item["_v"] = version
        return item

    def _from_item(self, item):
        doc = {k: _decode(k, v) for k, v in item.items() if k not in (self.key, "_v")}
        doc["_id"] = ObjectId(item[self.key])
        return doc

    def _rows(self, query):
        """Yield (document, version) for every item that matches the query."""
        if isinstance(query.get("_id"), ObjectId):
            item = self.table.get_item(
                Key={self.key: str(query["_id"])}, ConsistentRead=True).get("Item")
            items = [item] if item else []
        else:
            items, args = [], {"ConsistentRead": True}
            while True:
                page = self.table.scan(**args)
                items.extend(page["Items"])
                if "LastEvaluatedKey" not in page:
                    break
                args["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        for item in items:
            if item[self.key].startswith(EMAIL_PREFIX):
                continue
            doc = self._from_item(item)
            if _matches(doc, query):
                yield doc, item["_v"]

    def find(self, query=None):
        return Cursor(doc for doc, _ in self._rows(query or {}))

    def find_one(self, query):
        return next((doc for doc, _ in self._rows(query)), None)

    def count_documents(self, query):
        return len(self.find(query))

    def insert_one(self, doc):
        doc = {"_id": ObjectId(), **doc}
        item = self._to_item(doc, 1)
        unused = {"ConditionExpression": "attribute_not_exists(#k)",
                  "ExpressionAttributeNames": {"#k": self.key}}
        try:
            if self.name == "users":
                guard = {self.key: EMAIL_PREFIX + doc["email"]}
                self.table.meta.client.transact_write_items(TransactItems=[
                    {"Put": {"TableName": self.table.name, "Item": guard, **unused}},
                    {"Put": {"TableName": self.table.name, "Item": item, **unused}},
                ])
            else:
                self.table.put_item(Item=item, **unused)
        except ClientError as exc:
            if _condition_failed(exc):
                raise DuplicateKeyError("Duplicate item")
            raise
        return SimpleNamespace(inserted_id=doc["_id"])

    def _update(self, query, update):
        """Change one matching item safely; return the old document or None."""
        for _ in range(25):
            found = next(self._rows(query), None)
            if found is None:
                return None
            doc, version = found
            try:
                # Only write if nobody else changed the item since we read it.
                self.table.put_item(
                    Item=self._to_item(_apply(doc, update), version + 1),
                    ConditionExpression=Attr("_v").eq(version),
                )
                return doc
            except ClientError as exc:
                if not _condition_failed(exc):
                    raise
        raise RuntimeError("The item is busy. Please try again.")

    def update_one(self, query, update):
        count = 0 if self._update(query, update) is None else 1
        return SimpleNamespace(matched_count=count, modified_count=count)

    def find_one_and_update(self, query, update):
        return self._update(query, update)

    def update_many(self, query, update):
        for doc in self.find(query):
            self._update({**query, "_id": doc["_id"]}, update)

    def delete_one(self, query):
        doc = self.find_one(query)
        if doc:
            self.table.delete_item(Key={self.key: str(doc["_id"])})
            if self.name == "users":
                self.table.delete_item(Key={self.key: EMAIL_PREFIX + doc["email"]})

    def delete_many(self, query):
        for doc in self.find(query):
            self.table.delete_item(Key={self.key: str(doc["_id"])})

    def aggregate(self, pipeline):
        """Supports the dashboard totals: one $match followed by one $group of sums."""
        match, group = pipeline[0]["$match"], pipeline[1]["$group"]
        docs = self.find(match)
        if not docs:
            return []
        row = {"_id": None}
        for name, spec in group.items():
            if name != "_id":
                field = spec["$sum"]
                row[name] = sum(
                    d[field[1:]] if isinstance(field, str) else field for d in docs)
        return [row]


class DynamoDatabase:
    def __init__(self, region):
        resource = boto3.resource("dynamodb", region_name=region)
        for name in TABLES:
            setattr(self, name, Collection(resource, name))
