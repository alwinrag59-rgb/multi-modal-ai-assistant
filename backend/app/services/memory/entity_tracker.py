import re
import json
import uuid
from typing import Sequence
from sqlalchemy.orm import Session
from app.models.models import Entity
from app.repositories.conversation_repository import ConversationRepository

class EntityTracker:
    """Entity Tracking service linking named entities (people, orgs, locations, products, dates) to messages."""

    def __init__(self):
        self.repo = ConversationRepository()

    def extract_and_link_entities(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID | None,
        text_content: str
    ) -> list[Entity]:
        """Scans message content for candidate entity patterns and links entity records."""
        extracted_entities = []

        # 1. Capitalized Proper Nouns / Names (Person / Organization / Location candidate)
        capitalized = set(re.findall(r'\b[A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})*\b', text_content))
        for item in list(capitalized)[:5]:  # Cap at 5 auto-extracted entities per message
            # Filter out common sentence start words
            if item.lower() not in ("the", "this", "that", "there", "what", "where", "when", "here"):
                entity = Entity(
                    conversation_id=conversation_id,
                    message_id=message_id,
                    entity_name=item,
                    entity_type="person" if len(item.split()) > 1 else "custom",
                    attributes_json=json.dumps({"source": "auto_extracted"})
                )
                saved = self.repo.create_entity(db, entity)
                extracted_entities.append(saved)

        # 2. Date patterns (YYYY-MM-DD, Month DD YYYY)
        dates = re.findall(r'\b(?:\d{4}-\d{2}-\d{2}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4})\b', text_content, re.IGNORECASE)
        for d in dates:
            entity = Entity(
                conversation_id=conversation_id,
                message_id=message_id,
                entity_name=d,
                entity_type="date",
                attributes_json=json.dumps({"source": "auto_extracted"})
            )
            saved = self.repo.create_entity(db, entity)
            extracted_entities.append(saved)

        return extracted_entities

    def create_custom_entity(
        self,
        db: Session,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID | None,
        name: str,
        entity_type: str,
        attributes: dict | None = None
    ) -> Entity:
        """Manually registers an entity linked to a conversation or message."""
        valid_types = ("person", "organization", "location", "product", "date", "custom")
        etype = entity_type.lower() if entity_type.lower() in valid_types else "custom"
        
        entity = Entity(
            conversation_id=conversation_id,
            message_id=message_id,
            entity_name=name.strip(),
            entity_type=etype,
            attributes_json=json.dumps(attributes) if attributes else "{}"
        )
        return self.repo.create_entity(db, entity)

    def get_conversation_entities(self, db: Session, conversation_id: uuid.UUID) -> Sequence[Entity]:
        """Lists active entities bound to a conversation thread."""
        return self.repo.get_entities_for_conversation(db, conversation_id)
