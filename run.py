from app import create_app

app = create_app()

if __name__ == "__main__":
    # debug=False + use_reloader=False in production; reloader would spawn a
    # second process and double-register the APScheduler jobs.
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
