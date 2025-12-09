# library_manager/_init_.py
_all_ = ["book", "inventory"]


from dataclasses import dataclass


class Book:
    title: str
    author: str
    isbn: str
    status: str = "available"  # either 'available' or 'issued'

    def _post_init_(self):
        # normalize status
        if self.status not in ("available", "issued"):
            self.status = "available"

    def _str_(self) -> str:
        return f"{self.title} — {self.author} (ISBN: {self.isbn}) [{self.status}]"

    def to_dict(self) -> dict:
        return asdict(self)

    def issue(self) -> bool:
        """Mark the book as issued. Return True if successful, False if already issued."""
        if self.status == "issued":
            return False
        self.status = "issued"
        return True

    def return_book(self) -> bool:
        """Mark the book as available. Return True if successful, False if already available."""
        if self.status == "available":
            return False
        self.status = "available"
        return True

    def is_available(self) -> bool:
        return self.status == "available"


---

## File: `library_manager/inventory.py`

python
# library_manager/inventory.py
import json
import logging
from pathlib import Path
from typing import List, Optional
from .book import Book

logger = logging.getLogger(_name_)


class LibraryInventory:
    def _init_(self, data_file: Optional[Path] = None):
        self.books: List[Book] = []
        self.data_file = Path(data_file) if data_file else Path("catalog.json")
        logger.info("LibraryInventory created. Data file: %s", self.data_file)

    # ----- CRUD & helpers -----
    def add_book(self, book: Book) -> None:
        if self.search_by_isbn(book.isbn):
            logger.error("Attempted to add book with duplicate ISBN: %s", book.isbn)
            raise ValueError("Book with this ISBN already exists")
        self.books.append(book)
        logger.info("Added book: %s", book)

    def search_by_title(self, title_query: str) -> List[Book]:
        q = title_query.lower().strip()
        results = [b for b in self.books if q in b.title.lower()]
        logger.info("search_by_title '%s' -> %d results", title_query, len(results))
        return results

    def search_by_isbn(self, isbn: str) -> Optional[Book]:
        for b in self.books:
            if b.isbn == isbn:
                logger.info("search_by_isbn '%s' -> found", isbn)
                return b
        logger.info("search_by_isbn '%s' -> not found", isbn)
        return None

    def display_all(self) -> List[str]:
        return [str(b) for b in self.books]

    # ----- issue / return helpers -----
    def issue_book_by_isbn(self, isbn: str) -> bool:
        book = self.search_by_isbn(isbn)
        if not book:
            logger.error("issue_book_by_isbn: ISBN not found %s", isbn)
            raise LookupError("Book not found")
        if not book.issue():
            logger.error("issue_book_by_isbn: Book already issued %s", isbn)
            return False
        logger.info("Book issued: %s", isbn)
        return True

    def return_book_by_isbn(self, isbn: str) -> bool:
        book = self.search_by_isbn(isbn)
        if not book:
            logger.error("return_book_by_isbn: ISBN not found %s", isbn)
            raise LookupError("Book not found")
        if not book.return_book():
            logger.error("return_book_by_isbn: Book already available %s", isbn)
            return False
        logger.info("Book returned: %s", isbn)
        return True

    # ----- persistence -----
    def save_to_file(self) -> None:
        try:
            data = [b.to_dict() for b in self.books]
            self.data_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
            logger.info("Saved %d books to %s", len(self.books), self.data_file)
        except Exception as e:
            logger.exception("Failed to save catalog: %s", e)
            raise

    def load_from_file(self) -> None:
        if not self.data_file.exists():
            logger.warning("Data file not found, starting with empty catalog: %s", self.data_file)
            self.books = []
            return

        try:
            raw = self.data_file.read_text(encoding="utf-8")
            parsed = json.loads(raw)
            if not isinstance(parsed, list):
                raise ValueError("Invalid catalog format")
            self.books = [Book(**item) for item in parsed]
            logger.info("Loaded %d books from %s", len(self.books), self.data_file)
        except json.JSONDecodeError:
            logger.exception("JSON decode error while loading catalog. Starting empty and backing up file.")
            # backup the corrupted file
            try:
                backup = self.data_file.with_suffix(self.data_file.suffix + ".corrupt")
                self.data_file.rename(backup)
                logger.info("Renamed corrupted file to %s", backup)
            except Exception:
                logger.exception("Failed to backup corrupted file")
            self.books = []
        except Exception:
            logger.exception("Unexpected error while loading catalog")
            self.books = []


---

## File: `cli/main.py`

python
# cli/main.py
import logging
from pathlib import Path
from library_manager.inventory import LibraryInventory
from library_manager.book import Book

# Configure root logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("cli")

DATA_PATH = Path("catalog.json")


def prompt_non_empty(prompt_text: str) -> str:
    while True:
        val = input(prompt_text).strip()
        if val:
            return val
        print("Input cannot be empty. Try again.")


def confirm(prompt_text: str) -> bool:
    resp = input(f"{prompt_text} (y/n): ").strip().lower()
    return resp.startswith("y")


def main():
    inv = LibraryInventory(DATA_PATH)
    try:
        inv.load_from_file()
    except Exception:
        logger.exception("Failed to load initial catalog")

    while True:
        print("\n--- Library Inventory Menu ---")
        print("1. Add Book")
        print("2. Issue Book")
        print("3. Return Book")
        print("4. View All Books")
        print("5. Search")
        print("6. Exit")

        choice = input("Choose option (1-6): ").strip()
        try:
            if choice == "1":
                title = prompt_non_empty("Title: ")
                author = prompt_non_empty("Author: ")
                isbn = prompt_non_empty("ISBN: ")
                try:
                    inv.add_book(Book(title=title, author=author, isbn=isbn))
                    inv.save_to_file()
                    print("Book added.")
                except ValueError as e:
                    print("Error:", e)

            elif choice == "2":
                isbn = prompt_non_empty("ISBN to issue: ")
                try:
                    ok = inv.issue_book_by_isbn(isbn)
                    if ok:
                        inv.save_to_file()
                        print("Book issued.")
                    else:
                        print("Book was already issued.")
                except LookupError as e:
                    print("Error:", e)

            elif choice == "3":
                isbn = prompt_non_empty("ISBN to return: ")
                try:
                    ok = inv.return_book_by_isbn(isbn)
                    if ok:
                        inv.save_to_file()
                        print("Book returned.")
                    else:
                        print("Book was already available.")
                except LookupError as e:
                    print("Error:", e)

            elif choice == "4":
                items = inv.display_all()
                if not items:
                    print("No books in catalog.")
                else:
                    print("\nCatalog:")
                    for line in items:
                        print(" - ", line)

            elif choice == "5":
                sub = input("Search by (t)itle or (i)sn: ").strip().lower()
                if sub == "t":
                    q = prompt_non_empty("Title query: ")
                    results = inv.search_by_title(q)
                    if results:
                        for b in results:
                            print(" - ", b)
                    else:
                        print("No matches.")
                elif sub == "i":
                    q = prompt_non_empty("ISBN: ")
                    b = inv.search_by_isbn(q)
                    if b:
                        print(b)
                    else:
                        print("Not found.")
                else:
                    print("Invalid search type.")

            elif choice == "6":
                if confirm("Save and exit?"):
                    try:
                        inv.save_to_file()
                    except Exception:
                        logger.exception("Error saving data on exit")
                print("Goodbye!")
                break

            else:
                print("Choose a number between 1 and 6.")

        except Exception as e:
            # catch-all so the CLI doesn't crash on unexpected user input
            logger.exception("Unexpected error in main loop: %s", e)
            print("An unexpected error occurred. Check logs.")


if _name_ == "_main_":
    main()


---

## File: `README.md`

`md
# Library Manager (CLI)

Lightweight CLI app to manage a small library inventory (add/issue/return/search) with JSON persistence.

## Run

bash
python -m cli.main
`

## Project layout

* library_manager/book.py — Book dataclass
* library_manager/inventory.py — Inventory + persistence
* cli/main.py — menu-driven CLI
* catalog.json — data file (created automatically)

## Logging

App uses Python's logging module. Check console output for INFO/ERROR logs.



---

## File: `.gitignore`



*pycache*/
*.pyc
catalog.json
*.corrupt
.env



---

## File: `requirements.txt`



# No external dependencies. Uses stdlib (dataclasses, pathlib, json, logging)

`

---

## File: `tests/test_inventory.py` (bonus)

python
# tests/test_inventory.py
import unittest
from pathlib import Path
import json
from library_manager.inventory import LibraryInventory
from library_manager.book import Book


class InventoryTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path("test_catalog.json")
        if self.tmp.exists():
            self.tmp.unlink()
        self.inv = LibraryInventory(self.tmp)

    def tearDown(self):
        if self.tmp.exists():
            self.tmp.unlink()

    def test_add_and_search(self):
        b = Book(title="A", author="Author", isbn="111")
        self.inv.add_book(b)
        found = self.inv.search_by_isbn("111")
        self.assertIsNotNone(found)
        self.assertEqual(found.title, "A")

    def test_save_and_load(self):
        b1 = Book(title="A", author="X", isbn="1")
        b2 = Book(title="B", author="Y", isbn="2")
        self.inv.add_book(b1)
        self.inv.add_book(b2)
        self.inv.save_to_file()
        # create new instance and load
        inv2 = LibraryInventory(self.tmp)
        inv2.load_from_file()
        self.assertEqual(len(inv2.books), 2)


if _name_ == "_main_":
    unittest.main()
````

---

### Notes

* All file and input operations use try/except in their respective modules. The CLI uses a safe main loop to avoid crashes due to bad input.
* You can tweak catalog.json path in cli/main.py by editing `DA