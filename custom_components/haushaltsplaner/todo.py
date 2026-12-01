"""To-do-Liste mit allen fälligen bzw. bald fälligen Aufgaben (z. B. für Assist)."""

from __future__ import annotations

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HaushaltsplanerConfigEntry
from .const import STATUS_DUE, STATUS_OVERDUE, STATUS_SOON
from .entity import HaushaltsplanerEntity
from .logic import TaskError, parse_date


async def async_setup_entry(
    hass: HomeAssistant, entry: HaushaltsplanerConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([HaushaltsplanerTodo(entry.runtime_data)])


class HaushaltsplanerTodo(HaushaltsplanerEntity, TodoListEntity):
    _attr_translation_key = "todo"
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.SET_DUE_DATE_ON_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(self, manager) -> None:
        super().__init__(manager)
        self._attr_unique_id = f"{manager.entry.entry_id}_todo"

    @property
    def todo_items(self) -> list[TodoItem]:
        items = []
        for task in self.manager.tasks.values():
            st = self.manager.state_of(task)
            if st.status not in (STATUS_OVERDUE, STATUS_DUE, STATUS_SOON):
                continue
            items.append(
                TodoItem(
                    summary=task["name"],
                    uid=task["id"],
                    status=TodoItemStatus.NEEDS_ACTION,
                    due=st.due_date,
                    description=st.detail + (f"\n{task['notes']}" if task.get("notes") else ""),
                )
            )
        items.sort(key=lambda i: (i.due is None, i.due))
        return items

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Neue Aufgabe (z. B. per Sprache): standardmäßig monatlich."""
        try:
            await self.manager.async_save_task(
                {
                    "name": item.summary,
                    "next_due": item.due.isoformat() if item.due else None,
                    "notes": item.description or "",
                }
            )
        except TaskError as err:
            raise HomeAssistantError(str(err)) from err

    async def async_update_todo_item(self, item: TodoItem) -> None:
        task = self.manager.tasks.get(item.uid)
        if task is None:
            raise HomeAssistantError("Aufgabe nicht gefunden")
        if item.status == TodoItemStatus.COMPLETED:
            await self.manager.async_complete(task["id"])
            return
        if item.due and (due := parse_date(item.due)):
            await self.manager.async_save_task({"id": task["id"], "next_due": due.isoformat()})
