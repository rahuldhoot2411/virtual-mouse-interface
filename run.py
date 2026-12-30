if __name__ == "__main__":
    from db.connection import ConfigurationError, connection_options

    try:
        connection_options()
        from app import app
    except ConfigurationError as error:
        raise SystemExit(str(error)) from None

    app.run(host="127.0.0.1", debug=False, load_dotenv=False)
