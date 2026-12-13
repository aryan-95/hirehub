def render(event_type: str, d: dict) -> list[tuple[str, str, str]]:
    """Returns a list of (to, subject, body)."""
    if event_type == "application.created":
        return [
            (d["candidate_email"],
             f"Application received: {d['job_title']} at {d['company']}",
             f"Hi {d['candidate_name']},\n\nWe received your application for {d['job_title']} at {d['company']}. "
             f"The recruiter will review it and you'll be notified when the status changes.\n\n- HireHub"),
            (d["recruiter_email"],
             f"New applicant for {d['job_title']}",
             f"{d['candidate_name']} ({d['candidate_email']}) applied to {d['job_title']}. "
             f"Open HireHub to review the application.\n\n- HireHub"),
        ]
    if event_type == "application.status_changed":
        return [(
            d["candidate_email"],
            f"Update on your application: {d['job_title']}",
            f"Hi {d['candidate_name']},\n\nYour application for {d['job_title']} at {d['company']} "
            f"is now: {d['status'].upper()}.\n\n- HireHub",
        )]
    return []
