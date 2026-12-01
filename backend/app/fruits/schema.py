"""What a fruit is, defined once.

A fruit is a connector: one source the app tracks for a user, plus a plain-text ask that says
how its output is used and formatted. The loader, the runner and the tests all import these
models, so a renamed field fails loudly instead of silently producing an empty value.

A manifest never holds a secret. `auth.secret_ref` is only a pointer into the encrypted
connections store. Unknown fields are rejected, so a pasted token cannot slip in as an extra key.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SLUG = r"^[a-z][a-z0-9-]{0,62}$"
SNAKE = r"^[a-z][a-z0-9_]{0,63}$"


class FruitAuth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["none", "api_key", "oauth2"] = "none"
    secret_ref: str = Field(default="", pattern=r"^([a-z][a-z0-9_]{0,63})?$")
    scopes: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _needs_pointer(self) -> "FruitAuth":
        if self.type != "none" and not self.secret_ref:
            raise ValueError("auth.secret_ref is required when auth.type is not 'none'")
        return self


class FruitTool(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=SNAKE)
    description: str = Field(default="", max_length=300)
    read_only: bool = True


class FruitManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=SLUG)
    description: str = Field(min_length=1, max_length=300)
    user_id: str = Field(pattern=SNAKE)  # whose fruit this is; every fruit belongs to one user
    handler: str = Field(default="", pattern=r"^([a-z][a-z0-9-]{0,62})?$")  # code that runs it; blank = same as name
    mode: Literal["read", "write"] = "read"
    enabled: bool = True
    auth: FruitAuth = Field(default_factory=FruitAuth)
    tools: list[FruitTool] = Field(default_factory=list, max_length=20)
    # How this fruit's output is used and formatted, in the owner's own words. The runner only
    # carries it; whichever model writes the issue reads it. It never grants permission.
    ask: str = Field(default="", max_length=1000)
    on_error: Literal["skip"] = "skip"
    timeout_seconds: float = Field(default=20, gt=0, le=120)

    @model_validator(mode="after")
    def _read_fruit_has_only_read_tools(self) -> "FruitManifest":
        if self.mode == "read":
            bad = [t.name for t in self.tools if not t.read_only]
            if bad:
                raise ValueError(f"a read fruit cannot declare write tools: {', '.join(bad)}")
        return self
