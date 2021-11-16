import discord
from discord import user
from discord.ext import commands
from discord.utils import get
import random
import aiohttp
import urllib.parse
from aiocache import Cache
from keys import *
import random
import aiofiles
import os
import json

os.chdir(os.path.dirname(os.path.abspath(__file__)))

cache = Cache(Cache.MEMORY)

description = '''A bot to host tournaments for Minecraft through the Challonge API'''

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix='-', description=description, intents=intents)

muted = []
discordid = []
timezonelist = []

@bot.event
async def on_ready():
    print(f'Logged in as {bot.user} (ID: {bot.user.id})')
    print('------')

async def is_owner(ctx):
    return ctx.author.id == 423263684589125643

async def is_tm(ctx):
    for x in ctx.author.roles:
        if x.id == 893244832145870900:
            return True
    return False

async def is_admin(ctx):
    for x in ctx.author.roles:
        if x.id == 893954974319542363:
            return True
    return False

async def is_sser(ctx):
    for x in ctx.author.roles:
        if x.id == 897008514046771210:
            return True
    return False

async def is_part(ctx):
    for x in ctx.author.roles:
        if x.id == 893259969611329536:
            return True
    return False

async def in_channel(ctx, channel):
    return str(ctx.channel) == channel

async def get_tz(tz):
    time = tz.lower()
    async with aiofiles.open("timezones.json", mode = 'r') as f:
            times = json.loads(await f.read())
    return times[time]

@bot.event
async def on_message_delete(message):
    if message.author.id != bot.user.id:
        await get(message.guild.channels, id = 893652371576610816).send(f"Message from **{message.author}** was deleted '{message.content}' in <#{message.channel.id}>")

@bot.event
async def on_member_join(user):
    for x in muted:
        if user.id == x:
            await user.add_roles(get(user.guild.roles, id = 893654222984318996))

@bot.event
async def on_member_leave(user):
    for x in discordid:
        if str(user.id) == x:
            partid = await cache.get(str(user.id))
            async with aiohttp.ClientSession() as session:
                async with session.delete(f'https://api.challonge.com/v1/tournaments/{tourneyid}/participants/{partid}.json?api_key={challonge_key}') as r:
                    if r.status == 200:
                        global timezonelist
                        idkey = await cache.get(partid)
                        if idkey['timezone'] != None:
                            timezonelist.remove(idkey['timezone'])
                        discordid.remove(str(user.id))
                        await cache.delete(str(partid))
                        await cache.delete(str(user.id))
                        try:
                            get(user.guild.members, id = user.id).remove_roles(get(user.guild.roles, id = 893259969611329536))
                        except:
                            pass
                        print(f"{user} was removed from the tourney because they left.")
                    else:
                        print(f"Failed to remove {user} from tournament")

@bot.event
async def on_message_edit(before, after):
    if before.author.id != bot.user.id:
        await get(before.guild.channels, id = 893652371576610816).send(f"**{before.author}** edited their message in <#{before.channel.id}> from '{before.content}' to '{after.content}'")

#set current tourney id
@bot.command()
async def settourney(ctx, id: str):
    if await is_tm(ctx) == True:
        global tourneyid
        tourneyid = id
        await ctx.reply(f"Tourney id set to '{tourneyid}'.")

#create a tourney
@bot.command()
async def createtourney(ctx, name: str):
    if await is_tm(ctx) == True:
        name = urllib.parse.quote_plus(name, safe='')
        async with aiohttp.ClientSession() as session:
            async with session.post(f'https://api.challonge.com/v1/tournaments.json?api_key={challonge_key}&tournament[name]={name}&tournament[sequential_pairings]=True&tournament[hold_third_place_match]=True') as r:
                if r.status == 200:
                    js = await r.json()
                    await get(ctx.guild.channels, id = 893653338414022666).send((js['tournament']['full_challonge_url']))
                    global tourneyid
                    tourneyid = js['tournament']['url']
                    print(f"Tourney with id '{tourneyid}' has been created by {ctx.author}.")
                    global timezonelist
                    timezonelist = []
                else:
                    await ctx.reply(r.status)

#add a player to current tourney
@bot.command()
async def join(ctx, ign: str, *tz):
    if await in_channel(ctx, 'sign-up') == True or await is_tm(ctx) == True:
        if ''.join(tz) == '':
            await ctx.reply("Please use the format '-join {ign} {timezone}'")
        else:
            try:
                time = await get_tz(''.join(tz))
                hastz = True
            except:
                print(f'{ctx.author} tried to sign up with {"".join(tz)}, which is not currently in the timezone list.')
                hastz = False
            global tourneyid
            async with aiohttp.ClientSession() as session:
                msg = await ctx.reply('Connecting to mojang...')
                async with session.get(f'https://api.mojang.com/users/profiles/minecraft/{ign}') as r:
                    if r.status == 200:
                        mojang = await r.json()
                        uuid = str(mojang["id"])
                        hasuuid = True
                    else:
                        hasuuid = False
                if hasuuid == True:
                    await msg.edit(content = 'Connecting to hypixel...')
                    async with session.get(f'https://api.hypixel.net/player?key={hypixel_key}&uuid={uuid}') as r:
                        if r.status == 200:
                            hypixel = await r.json()
                            try:
                                userDiscord = hypixel["player"]["socialMedia"]["links"]["DISCORD"]
                                hasdiscord = True
                            except:
                                await msg.edit(content = "No discord associated with this player.\nIf you want to link your account, get on hypixel, type /profile, click on 'Social Media', click on Discord, and put ```{}```Then you can come back and sign up again.\nOtherwise, ping a tournament manager and they'll add you.".format(ctx.author))
                                hasdiscord = False
                        else:
                            await msg.edit(content = r.status)
                else:
                    await msg.edit(content = "User does not not exist, please check your spelling and try again.")
                try:
                    if hasdiscord == True and str(userDiscord) == str(ctx.author):
                        if hastz == True:
                            global timezonelist
                            timezonelist.append(time)
                            timezonelist.sort()
                            sametz = timezonelist.count(time)-1
                            seed = random.randint(timezonelist.index(time), timezonelist.index(time)+sametz)+1
                        else:
                            time = None
                            seed = 1
                        await msg.edit(content = 'Connecting to tournament...')
                        async with session.post(f'https://api.challonge.com/v1/tournaments/{tourneyid}/participants.json?api_key={challonge_key}&participant[name]={ign}&participant[seed]={seed}') as r:
                            if r.status == 200:
                                await msg.edit(content = f"You have been added to this tournament as '{ign}'.")
                                participant = await r.json()
                                partid = participant['participant']['id']
                                print(f'{ign} ({ctx.author}) ({partid}) was added to tournament {tourneyid}.')
                                guild = ctx.message.guild
                                await ctx.author.add_roles(get(guild.roles, id = 893259969611329536))
                                discordid.append(str(ctx.author.id))
                                await cache.set(str(ctx.author.id), participant['participant']['id'])
                                await cache.set(participant['participant']['id'], {'ign':ign, 'user':ctx.author.id, 'timezone':time})
                                try:
                                    await ctx.author.edit(nick = ign)
                                except:
                                    pass
                            else:
                                await msg.edit(content = 'You are already in this tournament.')
                                print(await r.json())
                    elif hasdiscord == True:
                        await msg.edit(content = 'You will be added to the tournament when a mod comes online. <@&893244832145870900>')
                except:
                    pass

#lets a tm report the winner and score of a match
@bot.command()
async def finish(ctx, winner: discord.Member, *scores):
    if await is_tm(ctx) == True:
        participantid = await cache.get(str(winner.id))
        if ''.join(scores) == '':
            scores = '0-0'
        else:
            scores = ','.join(scores)
        async with aiohttp.ClientSession() as session:
            async with session.get(f'https://api.challonge.com/v1/tournaments/{tourneyid}/matches.json?api_key={challonge_key}&state=open&participant_id={participantid}') as r:
                if r.status == 200:
                    success = True
                    resp = await r.json()
                    matchid = resp[0]['match']['id']
                else:
                    success = False
                    await ctx.reply(r.status)
                    print(await r.json)
            if success == True:
                async with session.put(f'https://api.challonge.com/v1/tournaments/{tourneyid}/matches/{matchid}.json?api_key={challonge_key}&match[scores_csv]={scores}&match[winner_id]={participantid}') as r:
                    if r.status == 200:
                        await ctx.send(f'Congrats on your win! Scores have been successfully updated for match {matchid}.')
                        for x in ctx.channel.overwrites:
                            if x.id != 892528099881795635 and x.id != 893259969611329536 and x.id != 897008514046771210:
                                await ctx.channel.set_permissions(x, send_messages = False, read_messages = True)
                        await ctx.channel.edit(name = '✅' + ctx.channel.name)
                    else:
                        await ctx.reply(r.status)
                        print(await r.json())

#creates channels for current round
@bot.command()
async def createchannels(ctx, round: int, finishby: str, rounds: str):
    if await is_tm(ctx) == True:
        guild = ctx.message.guild
        cat = await guild.create_category(f'round {str(round)}')
        async with aiohttp.ClientSession() as session:
            async with session.get(f'https://api.challonge.com/v1/tournaments/{tourneyid}/matches.json?api_key={challonge_key}&state=open') as r:
                created = 0
                total = len(await r.json())
                msg = await ctx.reply('0/{}'.format(total))
                for x in await r.json():
                    if x['match']['round'] == round:
                        player1 = await cache.get(x['match']['player1_id'])
                        player2 = await cache.get(x['match']['player2_id'])
                        overwrites = {
                            guild.default_role: discord.PermissionOverwrite(read_messages=False),
                            get(guild.roles, id = 893244832145870900): discord.PermissionOverwrite(read_messages=True, send_messages=True),
                            get(guild.roles, id = 897008514046771210): discord.PermissionOverwrite(read_messages=True, send_messages=True),
                            get(ctx.guild.members, id = player1['user']): discord.PermissionOverwrite(read_messages=True),
                            get(ctx.guild.members, id = player2['user']): discord.PermissionOverwrite(read_messages=True)
                        }
                        channel = await guild.create_text_channel('{}-vs-{}'.format(player1['ign'], player2['ign']), category = cat, overwrites = overwrites)
                        await channel.send("<@&893259969611329536>\nWelcome to Winter Tour round {}.\nYou will have until {} to finish your games.\nGames are a {} and ties are replayed. (A tie is when the timer finishes and both players have the same score only)\nPing <@&893244832145870900> when the rounds are finished, with screenshots of the games. If no proof can be sent and the loser doesn't vouch that they lost, the games are to be replayed.".format(round, finishby, rounds))
                    created += 1
                    print(f'{created}/{total}')
                    await msg.edit(content = f'{created}/{total}')
        print('All channels created!')

#adds player without requiring linking
@bot.command()
async def addplayer(ctx, user: discord.Member, ign, *tz):
    if await is_tm(ctx) == True:
        if ''.join(tz) == '':
            await ctx.reply("Please use the format '-addplayer {@player} {ign} {timezone}'")
        else:
            try:
                time = await get_tz(''.join(tz))
                hastz = True
            except:
                print(f'{ctx.author} tried to sign someone up with {"".join(tz)}, which is not currently in the timezone list.')
                hastz = False
                time = None
            msg = await ctx.reply(content = 'Connecting to tournament...')
            if hastz == True:
                global timezonelist
                timezonelist.append(time)
                timezonelist.sort()
                sametz = timezonelist.count(time)-1
                seed = random.randint(timezonelist.index(time), timezonelist.index(time)+sametz)+1
            else:
                seed = 1
            async with aiohttp.ClientSession() as session:
                async with session.post(f'https://api.challonge.com/v1/tournaments/{tourneyid}/participants.json?api_key={challonge_key}&participant[name]={ign}&participant[seed]={seed}') as r:
                    if r.status == 200:
                        await msg.edit(content = f"{user} was added to the tournament as '{ign}'.")
                        participant = await r.json()
                        partid = participant['participant']['id']
                        print(f'{ign} ({user}) ({partid}) was added to tournament {tourneyid}.')
                        guild = ctx.message.guild
                        await user.add_roles(get(guild.roles, id = 893259969611329536))
                        discordid.append(str(user.id))
                        await cache.set(str(user.id), participant['participant']['id'])
                        await cache.set(participant['participant']['id'], {'ign':ign, 'user':user.id, 'timezone': time})
                        await user.edit(nick = ign)

#finalize the tournament
@bot.command()
async def finalize(ctx):
    if await is_tm(ctx) == True:
        async with aiohttp.ClientSession() as session:
            async with session.post(f'https://api.challonge.com/v1/tournaments/{tourneyid}/finalize.json?api_key={challonge_key}&include_participants=1') as r:
                if r.status == 200:
                    resp = await r.json()
                    for x in resp['tournament']['participants']:
                        if x['participant']['final_rank'] == 1:
                            winnerid = x['participant']['id']
                    winner = await cache.get(winnerid)
                    await ctx.reply('Tournament finished! Congrats <@!{}> for winning this tourney!'.format(str(winner['user'])))

#deletes all mt tournaments besides the current one
@bot.command()
async def clear(ctx):
    if await is_owner(ctx) == True:
        async with aiohttp.ClientSession() as session:
            async with session.get(f'https://api.challonge.com/v1/tournaments.json?api_key={challonge_key}') as r:
                for x in await r.json():
                    if x['tournament']['url'] != '5lhhj9jn':
                        async with session.delete('https://api.challonge.com/v1/tournaments/{}.json?api_key={}'.format(x['tournament']['id'], challonge_key)) as e:
                            print('another one bites the dust')
                            if r.status != 200:
                                print(r.status)
                                break

#starts the current tourney
@bot.command()
async def start(ctx):
    if await is_tm(ctx) == True:
        async with aiohttp.ClientSession() as session:
            async with session.post(f'https://api.challonge.com/v1/tournaments/{tourneyid}/start.json?api_key={challonge_key}') as r:
                if r.status == 200:
                    await ctx.reply("Tourney has begun!")
                    await get(ctx.guild.channels, id = 894064752106541106).set_permissions(get(ctx.guild.roles, id = 892528099881795635), send_messages = False, read_messages = True)

#mute user
@bot.command()
async def mute(ctx, user: discord.Member):
    if await is_admin(ctx) == True or await is_sser(ctx) == True:
        await user.add_roles(get(user.guild.roles, id = 893654222984318996))
        await get(user.guild.channels, id = 893652371576610816).send(f'**{user}** was muted by **{ctx.author}**')
        muted.append(user.id)

#unmute user
@bot.command()
async def unmute(ctx, user: discord.Member):
    if await is_admin(ctx) == True:
        await user.remove_roles(get(user.guild.roles, id = 893654222984318996))
        await get(user.guild.channels, id = 893652371576610816).send(f'**{user}** was unmuted by **{ctx.author}**')

#a coinflip
@bot.command()
async def coinflip(ctx):
    if random.randint(1,2) == 1:
        await ctx.reply('Heads')
    else:
        await ctx.reply('Tails')

#remove player from tourney
@bot.command()
async def remove(ctx, userid: str):
    if await is_tm(ctx) == True:
        partid = await cache.get(userid)
        async with aiohttp.ClientSession() as session:
            async with session.delete(f'https://api.challonge.com/v1/tournaments/{tourneyid}/participants/{partid}.json?api_key={challonge_key}') as r:
                if r.status == 200:
                    await ctx.reply(f"**{userid}** has been removed from the tourney")
                    print(f"{userid} was removed from the tourney by {ctx.author}.")
                    global timezonelist
                    idkey = await cache.get(partid)
                    if idkey['timezone'] != None:
                        timezonelist.remove(idkey['timezone'])
                    discordid.remove(userid)
                    await cache.delete(str(partid))
                    await cache.delete(userid)
                    try:
                        await get(ctx.guild.members, id = int(userid)).remove_roles(get(ctx.guild.roles, id = 893259969611329536))
                    except:
                        pass
                else:
                    await ctx.reply(r.status)

#gives timezone to a player without one
@bot.command()
async def givetz(ctx, user: discord.Member, *tz):
    if await is_tm(ctx) == True:
        timezone = ''.join(tz)
        if timezone == '':
            await ctx.reply("Please give a timezone")
        else:
            try:
                time = await get_tz(timezone)
                good = True
                print(time)
            except:
                await ctx.reply("Timezone is not in list")
                good = False
            if good == True:
                partid = await cache.get(str(user.id))
                info = await cache.get(partid)
                global timezonelist
                if info['timezone'] != None:
                    timezonelist.remove(info['timezone'])
                timezonelist.append(time)
                timezonelist.sort()
                info['timezone'] = time
                await cache.set(partid, info)
                sametz = timezonelist.count(time)-1
                seed = random.randint(timezonelist.index(time), timezonelist.index(time)+sametz)+1
                async with aiohttp.ClientSession() as session:
                    async with session.put(f'https://api.challonge.com/v1/tournaments/{tourneyid}/participants/{partid}.json?api_key={challonge_key}&participant[seed]={seed}') as r:
                        if r.status == 200:
                            await ctx.reply("Timezone set and seed updated.")
                        else:
                            await ctx.reply(r.status)

#add a timezone to the timezone list
@bot.command()
async def addtz(ctx, timezone, number: int):
    if await is_tm(ctx):
        async with aiofiles.open("timezones.json", mode = 'r') as f:
            timezones = json.loads(await f.read())
        timezones[timezone] = number
        async with aiofiles.open("timezones.json", mode = 'w') as f:
            await f.write(json.dumps(timezones, indent = 4))
        await ctx.reply("Timezone added!")

#reopen a match
@bot.command()
async def reopen(ctx, matchid: str):
    if await is_tm(ctx) == True:
        async with aiohttp.ClientSession() as session:
            async with session.post(f'https://api.challonge.com/v1/tournaments/{tourneyid}/matches/{matchid}/reopen.json?api_key={challonge_key}') as r:
                if r.status == 200:
                    await ctx.reply("Match is reopened.")
                    await ctx.channel.edit(name = ctx.channel.name.lstrip('✅'))
                    for x in ctx.channel.overwrites:
                        if x.id != 892528099881795635 and x.id != 893259969611329536:
                            await ctx.channel.set_permissions(x, send_messages = True, read_messages = True)
                else:
                    await ctx.reply(r.status)

#backs up the cache to a file
@bot.command()
async def savecache(ctx):
    if await is_tm(ctx) == True:
        async with aiofiles.open("backup.json", mode = 'w') as f:
            backup = {}
            backup['tourneyid'] = tourneyid
            backup["discordids"] = discordid
            backup["partids"] = {}
            for x in discordid:
                partid = await cache.get(x)
                info = await cache.get(partid)
                backup["partids"][x] = {"participantid": partid, "info": info}
            print(backup)
            backupdump = json.dumps(backup, indent = 4)
            await f.write(backupdump)
        await ctx.reply("Cache has been saved!")

#loads cache from file
@bot.command()
async def loadcache(ctx):
    if await is_tm(ctx) == True:
        async with aiofiles.open("backup.json", mode = 'r') as f:
            backup = json.loads(await f.read())
            global tourneyid
            tourneyid = backup['tourneyid']
            for x in backup['discordids']:
                discordid.append(x)
                global timezonelist
                if backup['partids'][x]['info']['timezone'] != None:
                    timezonelist.append(backup['partids'][x]['info']['timezone'])
                await cache.set(x, backup['partids'][x]['participantid'])
                await cache.set(backup['partids'][x]['participantid'], backup['partids'][x]['info'])
        await ctx.reply("Cache has been loaded!")

#show cache
@bot.command()
async def showcache(ctx):
    if await is_tm(ctx) == True:
        async with aiofiles.open("backup.json", mode = 'r') as f:
            backup = json.loads(await f.read())
            print(backup)
            global timezonelist
            print(timezonelist)

#send message to category
@bot.command(brief= "Send message to category", description = "Sends a message to all channels in a category")
async def sendcategory(ctx, categoryid: int, *msg):
    if await is_tm(ctx) == True:
        category = get(ctx.guild.categories, id = categoryid)
        for x in category.text_channels:
            if "✅" not in x.name:
                await x.send(' '.join(msg))
        await ctx.reply("Done!")

@bot.command()
async def ping(ctx, *tz):
    await ctx.reply(await get_tz(''.join(tz)))
    print(timezonelist)

bot.run(discord_token)
