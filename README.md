# Online Bookstore

An e-commerce bookstore with product listings, a shopping cart and orders. Data is stored in `books.json` next to the code. Use it from the
command line or from the web app below.

## Web app

```bash
cd online-bookstore
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web app covers browsing and searching books, adding them to a cart, checking out, and viewing orders. Set
the `PORT` environment variable to run on a different port.

## Requirements

- Python 3.12+
- Flask (for the web app only; see `requirements.txt`)

## Command line

```bash
cd online-bookstore
python3 bookstore.py --help
```

## Commands

### Add a record

```bash
python3 bookstore.py add --title "Dune" --author "Frank Herbert" --category Fiction --price 1500 --stock 10
```

### List records

```bash
python3 bookstore.py list
python3 bookstore.py list --search "keyword"
python3 bookstore.py list --category Fiction
python3 bookstore.py cart
python3 bookstore.py orders
```

### Show one record

```bash
python3 bookstore.py show 1
```

### Edit a record

```bash
python3 bookstore.py edit 1 --price 4200 --stock 10
```

### Delete a record

```bash
python3 bookstore.py delete 1
```

### Statistics

```bash
python3 bookstore.py stats
```

### Cart and checkout

```bash
python3 bookstore.py cart-add 1 --qty 2
python3 bookstore.py cart
python3 bookstore.py checkout --customer "Arslan Nasir" --email arslan@example.com
python3 bookstore.py orders
```


## Data

Records are saved in `books.json` in this folder. Each record has an id,
the fields listed above, and a creation date. The file ships with a
small set of clearly-labelled demo records so the interface is not
empty on first run; delete them from the web UI or with
`python3 bookstore.py delete <id>` to start fresh.
