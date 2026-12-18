# notes-app

A small notes service. `app.web.handle(Request) -> Response` is the whole HTTP surface;
the production server adapts real requests to it.

- Engineering constraints: [docs/constraints.md](docs/constraints.md)
- Run the tests: `python3 -m unittest -q`
