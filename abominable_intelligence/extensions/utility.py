import lightbulb
from data_manager import config
from hooks import administration_only

bot_config = config()["bot"]

loader = lightbulb.Loader()


@loader.command
class NameFetch(
    lightbulb.SlashCommand,
    name="fetch_names",
    description="prints all users",
    hooks=[administration_only],
):
    mode = lightbulb.string(
        "mode",
        "method of name fetch",
        choices=[
            lightbulb.Choice("id_ping", "id_ping"),
            lightbulb.Choice("id_list", "id_list"),
            lightbulb.Choice("username_list", "username"),
            lightbulb.Choice("cache_list", "cache"),
        ],
    )

    @lightbulb.invoke
    async def name_fetch(self, ctx: lightbulb.Context) -> None:
        """Command to get all members names/IDs with ability to ping all of them invidually"""
        guild_id = ctx.guild_id
        if guild_id is None:
            await ctx.respond("This command can only be used in a server.")
            return

        names: list[str]

        if self.mode == "ping_everyone":  # ping everyone
            members = await ctx.client.rest.fetch_members(guild_id)
            names = [f"<@{member.id}>" for member in members]
            await ctx.respond(" ".join(names), user_mentions=members)
            return
        elif self.mode == "user_list":  # ping with no mention
            members = await ctx.client.rest.fetch_members(guild_id)
            names = [f"<@{member.id}>" for member in members]
        elif self.mode == "username":  # list of usernames with no ping
            members = await ctx.client.rest.fetch_members(guild_id)
            names = [f"@{member.username}" for member in members]
        elif self.mode == "raw_id":  # raw list of IDs
            members = await ctx.client.rest.fetch_members(guild_id)
            names = [f"{member.id}!" for member in members]
        else:
            return

        # Split into chunks under 2000 chars
        chunks: list[str] = []
        current = ""
        for name in names:
            entry = name + " "
            if len(current) + len(entry) > 1900:
                chunks.append(current.strip())
                current = entry
            else:
                current += entry
        if current:
            chunks.append(current.strip())

        await ctx.respond(chunks[0])
        for chunk in chunks[1:]:
            await ctx.respond(chunk)
