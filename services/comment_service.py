"""Service for PR comment formatting."""


class CommentService:
    """Service for formatting PR comments."""

    ROBOT_EMOJI: str = "🤖"

    @classmethod
    def prefix_comment(cls, comment: str) -> str:
        """
        Prefix a comment with the robot emoji.

        Args:
            comment: The comment text to prefix

        Returns:
            The comment with robot emoji prefix
        """
        return f"{cls.ROBOT_EMOJI} {comment}"
