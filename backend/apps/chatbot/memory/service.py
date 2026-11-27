"""
Conversation Memory Management Service
Handles context tracking, entity extraction, and memory summarization
"""

import json
import logging
import re
from typing import List, Dict
from datetime import datetime
from ..models import Conversation, Message, ConversationMemory, ConversationContext


logger = logging.getLogger(__name__)


class ConversationMemoryManager:
    """Manages all aspects of conversation memory and context"""
    
    def __init__(self, conversation_id):
        self.conversation = Conversation.objects.get(id=conversation_id)
        self.memory, _ = ConversationMemory.objects.get_or_create(
            conversation=self.conversation
        )
        self.context, _ = ConversationContext.objects.get_or_create(
            conversation=self.conversation
        )
    
    def get_recent_context(self, num_messages: int = 3) -> str:
        """Get last N messages as context string"""
        recent_messages = Message.objects.filter(
            conversation=self.conversation
        ).order_by('-created_at')[:num_messages]
        
        context_parts = []
        for msg in reversed(recent_messages):
            role = "User" if msg.role == "user" else "Assistant"
            # Truncate long messages (keep more for list answers)
            content = msg.content[:400] + ("..." if len(msg.content) > 400 else "")
            context_parts.append(f"{role}: {content}")
        
        return "\n".join(context_parts)
    
    def get_full_conversation_context(self) -> str:
        """Get entire conversation as context"""
        messages = Message.objects.filter(
            conversation=self.conversation
        ).order_by('created_at')[:50]  # Limit to prevent token overflow
        
        context_parts = []
        for i, msg in enumerate(messages, 1):
            role = "User" if msg.role == "user" else "Assistant"
            content = msg.content[:150] + ("..." if len(msg.content) > 150 else "")
            context_parts.append(f"{role} (Turn {i}): {content}")
        
        return "\n".join(context_parts)
    
    def extract_entities(self, text: str) -> Dict:
        """Extract legal entities from text"""
        entities = {
            'cases': self._extract_cases(text),
            'laws': self._extract_laws(text),
            'concepts': self._extract_concepts(text)
        }
        return entities
    
    def _extract_cases(self, text: str) -> List[str]:
        """Extract case names (e.g., 'Smith v. State', 'X v Y (2020)')"""
        # Pattern: "Word v. Word" or "Word v Word"
        pattern = r'(\w+(?:\s+\w+)?)\s+v\.?\s+(\w+(?:\s+\w+)?)'
        matches = re.findall(pattern, text, re.IGNORECASE)
        cases = []
        for m in matches:
            case_name = f"{m[0]} v. {m[1]}"
            if case_name not in cases:
                cases.append(case_name)
        return cases[:5]  # Limit to top 5
    
    def _extract_laws(self, text: str) -> List[str]:
        """Extract law/statute references"""
        laws = []
        patterns = [
            r'(Constitution(?:\s+Article\s+\d+)?)',
            r'((?:Cap|Chapter)\.\s+\d+)',
            r'((?:Section|Sec)\.\s+\d+)',
            r'(\w+\s+(?:Act|Law|Code)(?:\s+of\s+\d{4})?)',
        ]
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            laws.extend(matches)
        return list(dict.fromkeys(laws))[:5]  # Remove duplicates, limit to 5
    
    def _extract_concepts(self, text: str) -> List[str]:
        """Extract legal concepts"""
        concepts_dict = {
            'property rights': 'Property Rights',
            'inheritance': 'Inheritance',
            'land ownership': 'Land Ownership',
            'contract': 'Contract Law',
            'tort': 'Tort Law',
            'criminal liability': 'Criminal Liability',
            'constitutional rights': 'Constitutional Rights',
            'equality': 'Equality',
            'freedom of speech': 'Freedom of Speech',
            'due process': 'Due Process',
            'natural justice': 'Natural Justice',
            'succession': 'Succession',
            'testator': 'Testator',
            'intestate': 'Intestate',
        }
        
        found = []
        text_lower = text.lower()
        for concept_key, concept_display in concepts_dict.items():
            if concept_key in text_lower and concept_display not in found:
                found.append(concept_display)
        return found[:5]
    
    def update_conversation_memory(self, new_message: str, is_user: bool = True):
        """Update memory after each message"""
        # Extract entities from new message
        entities = self.extract_entities(new_message)
        
        # Update entity tracking for both user and assistant messages (helps follow-ups)
        self._add_entities_to_context(entities)
        
        # Update message count
        self.memory.message_count += 1
        
        # Generate summary for long conversations (every 10 messages)
        if self.memory.message_count % 10 == 0:
            self._generate_conversation_summary()
        
        self.memory.updated_at = datetime.now()
        self.memory.save()
    
    def _add_entities_to_context(self, entities: Dict):
        """Add newly found entities to context"""
        # Update cases
        for case in entities.get('cases', []):
            case_exists = any(
                e.get('name') == case for e in self.context.mentioned_cases
            )
            if not case_exists:
                self.context.mentioned_cases.append({
                    'name': case,
                    'first_mention': self.memory.message_count
                })
        
        # Update laws
        for law in entities.get('laws', []):
            law_exists = any(
                e.get('name') == law for e in self.context.mentioned_laws
            )
            if not law_exists:
                self.context.mentioned_laws.append({
                    'name': law,
                    'first_mention': self.memory.message_count
                })
        
        # Update concepts
        for concept in entities.get('concepts', []):
            if concept not in self.context.mentioned_concepts:
                self.context.mentioned_concepts.append(concept)
        
        # Limit arrays to prevent bloat
        self.context.mentioned_cases = self.context.mentioned_cases[-10:]
        self.context.mentioned_laws = self.context.mentioned_laws[-10:]
        self.context.mentioned_concepts = self.context.mentioned_concepts[-10:]
        
        self.context.save()
    
    def _generate_conversation_summary(self):
        """Generate summary of conversation for long contexts.

        The model comes from the registry, never a literal. This call used to
        hard-code `llama-3.1-8b-instant`; Groq retired it on 2026-08-16 and
        the bare `except: pass` below turned that into silence — every
        summarisation 404'd for months and long conversations quietly lost
        their memory with nothing in the logs to say so. A model id written
        here cannot be fixed by the .env that fixes every other tier, which
        is the whole reason tiers live in one place.
        """
        try:
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.output_parsers import StrOutputParser
            import os

            from ..llm.model_registry import models_from_env
            from ..llm.providers import build_chat

            api_key = os.getenv("GROQ_API_KEY")
            if not api_key:
                return

            # Summarisation is cheap, high-volume routing work, so it runs on
            # the light tier. Two sentences is well inside what that tier can
            # emit without spending its whole budget reasoning — but the
            # empty-output guard below exists because that is exactly how it
            # fails when it does.
            llm = build_chat(models_from_env()["light"], api_key)
            
            # Get recent messages to summarize
            start_idx = max(0, self.memory.last_summary_at)
            recent_msgs = list(
                Message.objects.filter(
                    conversation=self.conversation
                ).order_by('created_at')[start_idx:start_idx + 10]
            )
            
            if not recent_msgs:
                return
            
            conversation_text = "\n".join([
                f"{'User' if m.role == 'user' else 'Assistant'}: {m.content[:300]}"
                for m in recent_msgs
            ])
            
            summary_prompt = ChatPromptTemplate.from_template("""
Summarize this legal discussion in 1-2 sentences. Focus on:
1. Main legal questions asked
2. Key concepts/cases discussed
3. Important conclusions

Discussion:
{conversation}

Concise summary:""")
            
            chain = summary_prompt | llm | StrOutputParser()
            summary = (chain.invoke({"conversation": conversation_text}) or "").strip()
            if not summary:
                # A reasoning model that spent its budget thinking returns an
                # empty string, not an error. Advancing last_summary_at on
                # that would skip these messages permanently.
                logger.warning(
                    "Empty conversation summary for conversation %s",
                    self.conversation.id,
                )
                return

            # Append to existing summary
            if self.memory.summary:
                self.memory.summary = self.memory.summary + " | " + summary.strip()
            else:
                self.memory.summary = summary.strip()
            
            # Truncate if too long
            if len(self.memory.summary) > 1500:
                self.memory.summary = self.memory.summary[-1500:]
            
            self.memory.last_summary_at = self.memory.message_count
            self.memory.save()
        except Exception as exc:
            # Still non-fatal — a failed summary must not break the reply —
            # but no longer invisible. Silence here is what let a retired
            # model go unnoticed for months.
            logger.warning(
                "Conversation summary failed for conversation %s: %s: %s",
                self.conversation.id, type(exc).__name__, str(exc)[:200],
            )
    
    def get_memory_context_for_prompt(self) -> str:
        """Build full memory context for injecting into LLM prompt"""
        parts = []
        
        # Add conversation theme
        if self.memory.conversation_theme:
            parts.append(f"📌 Topic: {self.memory.conversation_theme}")
        
        # Add key entities already discussed
        entities_str = self._format_entities()
        if entities_str:
            parts.append(f"Already discussed:\n{entities_str}")
        
        # Add recent conversation (more important)
        recent = self.get_recent_context(3)
        if recent:
            parts.append(f"Recent context:\n{recent}")
        
        # Add summary if available (for long conversations)
        if self.memory.summary and self.memory.message_count > 10:
            parts.append(f"Summary: {self.memory.summary}")
        
        if not parts:
            return ""
        
        return "\n\n".join(parts)
    
    def _format_entities(self) -> str:
        """Format entities for display"""
        items = []
        
        if self.context.mentioned_cases:
            cases_list = self.context.mentioned_cases[-3:]  # Last 3
            cases_str = ", ".join([e['name'] for e in cases_list])
            items.append(f"  • Cases: {cases_str}")
        
        if self.context.mentioned_laws:
            laws_list = self.context.mentioned_laws[-3:]
            laws_str = ", ".join([e['name'] for e in laws_list])
            items.append(f"  • Laws: {laws_str}")
        
        if self.context.mentioned_concepts:
            concepts_str = ", ".join(self.context.mentioned_concepts[-3:])
            items.append(f"  • Concepts: {concepts_str}")
        
        return "\n".join(items)
    
    def get_conversation_summary_only(self) -> str:
        """Get just the summary for display"""
        if self.memory.summary:
            return self.memory.summary
        
        # If no summary yet, create a brief one
        messages = Message.objects.filter(
            conversation=self.conversation
        ).order_by('created_at')[:5]
        
        user_questions = [m.content[:80] for m in messages if m.role == 'user']
        if user_questions:
            return f"Discussion about: {', '.join(user_questions)}"
        
        return "Conversation started"
