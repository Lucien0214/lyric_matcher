DELAY=278
#Do NOT modify that const. It's auto modified by the program itself as i don't want to save another json file.

import pygame as pg
import os
import sys
import traceback
import sounddevice as sd
import librosa
import time
import numpy as np
import tempfile
import soundfile as sf

HEIGHT=300
WIDTH=1200

DARK=True

if DARK:
    WHITE=(255,255,255)
    GRAY=(155,155,155)
    BLACK=(30,30,40)
else:
    WHITE=(0,0,0)
    GRAY=(100,100,100)
    BLACK=(255,255,255)

MUSIC_FINISHED=1

class lyric_line:
    def __init__(self):
        self.inited=False

    def check_format(self,text:str,check_inited=True,timestamp_only=False):
        if check_inited and not self.inited:
            return (False,"[内部错误] 预检验歌词行:歌词行尚未初始化.\n    -->位于索引-1")
        #Check format
        state=0
        ind=0
        err=True
        msg=f"预检验歌词行:错误的时间戳字符.这个位置的字符必须为\"]\"或\")\".\n    -->位于索引{len(text)}"
        if timestamp_only:
            state=1
            err=False
        for char in text:
            if state==0:
                if char=="[" or char=="(":
                    state=1
                elif char==" ":
                    continue
                else:
                    err=True
                    msg=f"预检验歌词行:歌词行应以\"[\"或\"(\"开始.\n    -->位于索引{ind}"
                    break
            elif state==1 or state==2:
                if char.isdigit():
                    continue
                elif char==":" or char==".":
                    state+=1
                elif char==" ":
                    continue
                else:
                    err=True
                    msg=f"预检验歌词行:错误的时间戳字符.这个位置的字符必须为数字或\":\"或\".\".\n    -->位于索引{ind}"
                    break
            elif state==3:
                if char=="]" or char==")":
                    if not timestamp_only:
                        err=False
                        break
                    else:
                        err=True
                        msg=f"预检验歌词行:错误的时间戳字符.这个位置的字符必须为数字.\n    -->位于索引{ind}"
                elif char==" ":
                    continue
                elif char.isdigit():
                    continue
                else:
                    err=True
                    msg=f"预检验歌词行:错误的时间戳字符.这个位置的字符必须为数字或\"]\"或\").\n    -->位于索引{ind}"
                    break
            else:
                err=True
                msg=f"[内部错误] 预检验歌词行:错误的状态.\n    -->位于索引{ind}"
                break
            ind+=1
        if err:
            return (False,msg)
        else:
            return (True,None)
    
    def write(self,text:str):
        #Write lyric line
        t=self.check_format(text,False)
        if not t[0]:
            msg=f"写入歌词行:歌词行格式不正确.\n    -->位于索引-1\n{t[1]}"
            return (False,msg)
        timestamp=text.split("[")[1].split("]")[0].replace(":",".").replace(" ","")
        lrc=text.split("]")[1].strip()
        self.timestamp=timestamp
        self.lyric=lrc
        self.inited=True
        return (True,None)
    
    def check_same_timestamp(self,text:str):
        #Check multi-language lyric
        t=self.check_format(text)
        if not t[0]:
            msg=f"歌词行时间戳匹配检查:歌词行格式不正确.\n    -->位于索引-1\n{t[1]}"
            return (False,msg)
        timestamp=text.split("[")[1].split("]")[0].replace(":",".").replace(" ","")
        if self.timestamp==timestamp:
            return (True,True)
        else:
            return (True,False)
    
    def add_multi_language(self,text:str):
        #Add another language lyric
        t=self.check_same_timestamp(text)
        if not t[0]:
            msg=f"合并双语歌词行:检查时间戳匹配时失败.\n    -->位于索引-1\n{t[1]}"
            return (False,msg)
        elif not t[1]:
            return (False,"[内部错误] 合并双语歌词行:不完全匹配的时间戳.\n    -->位于字符索引0")
        lrc=text.split("]")[1].strip()
        self.lyric+="\n"+lrc
        return (True,None)
    
    def new_timestamp(self,text:str):
        t=self.check_format(text,timestamp_only=True)
        if not t[0]:
            return (False,f"修改歌词行时间戳:时间戳格式不正确.\n    -->位于索引-1\n{t[1]}")
        self.timestamp=text
        return (True,None)
    
    def new_lyric(self,text:str):
        self.lyric=text.strip()
    
    def to_string(self):
        if not self.inited:
            return (False,"[内部错误] 转换歌词行为字符串:歌词行尚未初始化.")
        string=""
        lyric=self.lyric.split("\n")
        for i in lyric:
            string+=f"[{self.timestamp}] {i}\n"
        return (True,string)

class lyric:
    def __init__(self):
        self.inited=False
    
    def write(self,text:str):
        #Write lyric
        self.lyric=[]
        lines=text.split("\n")
        skip_level=0
        err=False
        msg=""
        for line_idx in range(len(lines)):
            if lines[line_idx].strip()=="":
                continue
            if skip_level>0:
                skip_level-=1
                continue
            lrc_line=lyric_line()
            result=lrc_line.write(lines[line_idx])
            if not result[0]:
                err=True
                msg=f"写入歌词:歌词行写入时出错.\n    -->位于索引{line_idx}\n{result[1]}"
                break
            for i in range(line_idx+1,len(lines)):
                if lines[i].strip()=="":
                    continue
                result=lrc_line.check_same_timestamp(lines[i])
                if not result[0]:
                    err=True
                    msg=f"写入歌词:歌词行时间戳匹配检查时出错.\n    -->位于索引{i}\n{result[1]}"
                    break
                if result[1]:
                    result=lrc_line.add_multi_language(lines[i])
                    if not result[0]:
                        err=True
                        msg=f"写入歌词:合并双语歌词行时出错.\n    -->位于索引{i}\n{result[1]}"
                        break
                    skip_level+=1
                else:
                    break
            if err:
                break
            self.lyric.append(lrc_line)
        if err:
            return (False,msg)
        else:
            self.inited=True
            return (True,None)
    
    def load_from_file(self,file_path:str):
        #Load lyric from file
        if not os.path.exists(file_path):
            return (False,f"加载歌词:文件\"{file_path}\"不存在.\n    -->位于索引-1")
        if not os.path.isfile(file_path):
            return (False,f"加载歌词:文件\"{file_path}\"不是文件.\n    -->位于索引-1")
        try:
            try:
                with open(file_path,"r",encoding="utf-8") as f:
                    text=f.read()
            except UnicodeDecodeError:
                try:
                    with open(file_path,"r",encoding="gbk") as f:
                        text=f.read()
                except UnicodeDecodeError:
                    raise UnicodeDecodeError("尝试了utf-8和gbk, 没有一个编码加载成功.")
        except Exception:
            a=traceback.format_exc()
            print(a)
            return (False,f"加载歌词:读取文件\"{file_path}\"时出错.\n    -->位于索引-1\n{a}")
        result=self.write(text)
        if not result[0]:
            return (False,f"加载歌词:歌词写入时出错.\n    -->位于索引-1\n{result[1]}")
        return (True,None)
    
    def get_lyric(self,index:int):
        #Get lyric by timestamp
        if not self.inited:
            return (False,"[内部错误] 获取歌词:歌词尚未初始化.")
        if index<-1 or index>=len(self.lyric):
            return (False,"[内部错误] 获取歌词:索引超出范围.")
        if index==-1:
            lrc=lyric_line()
            lrc.write("[00:00.000]")
            return (True,lrc)
        return (True,self.lyric[index])

    def add_lyric(self,text:str,index:int=None):
        if index is None:
            index=len(self.lyric)
        lrc_line=lyric_line()
        result=lrc_line.write(text)
        if not result[0]:
            return (False,f"添加歌词:歌词行写入时出错.\n    -->位于索引{index}\n{result[1]}")
        if index<0 or index>len(self.lyric):
            return (False,"[内部错误] 添加歌词:索引超出范围.\n    -->位于索引-1")
        self.lyric.insert(index,lrc_line)
        return (True,None)

    def to_string(self):
        #Convert to string
        if not self.inited:
            return (False,"[内部错误] 转换歌词为字符串:歌词尚未初始化.")
        result=""
        for lrc_line in self.lyric:
            t=lrc_line.to_string()
            if not t[0]:
                return (False,f"转换歌词为字符串:歌词行转换为字符串时出错.\n    -->位于索引{self.lyric.index(lrc_line)}\n{t[1]}")
            result+=t[1]
        return (True,result)

class lyric_matcher:
    def __init__(self):
        self.tick=0
        self.inited=False
    
    def set_lyric(self,lrc:lyric):
        if not lrc.inited:
            return (False,"[内部错误] 设置管理器歌词:歌词尚未初始化.\n    -->位于索引-1")
        self.lyric=lrc
        self.inited=True
        self.idx=-1
        self.max=len(self.lyric.lyric)
        self.inited=True
        self.reset_data=self.lyric.to_string()
        if not self.reset_data[0]:
            return (False,f"设置管理器歌词:歌词转换为字符串时出错.\n    -->位于索引-1\n{self.reset_data[1]}")
        self.reset_data=self.reset_data[1]
        return (True,None)
    
    def reset(self):
        self.tick=0
        self.idx=-1
        result=self.lyric.write(self.reset_data)
        if not result[0]:
            return (False,f"重置管理器歌词:歌词写入时出错.\n    -->位于索引-1\n{result[1]}")
        self.max=len(self.lyric.lyric)
        return (True,None)

    def set_idx(self,idx:int):
        if not self.inited:
            return (False,"[内部错误] 设置管理器歌词索引:歌词尚未初始化.\n    -->位于索引-1")
        if idx<-1 or idx>=self.max:
            return (False,"[内部错误] 设置管理器歌词索引:索引超出范围.\n    -->位于索引-1")
        self.idx=idx
    
    def show(self,screen:pg.Surface,music_progress:tuple[int,int],paused=False):
        if not self.inited:
            return (False,"[内部错误] 显示歌词:歌词尚未初始化.\n    -->位于索引-1")
        self.height=screen.get_height()
        self.width=screen.get_width()
        now_lrc=self.lyric.get_lyric(self.idx) if self.idx>=0 else (True,"")
        next_lrc=self.lyric.get_lyric(self.idx+1) if self.idx+1<self.max else (True,"===End===按键结束===")
        if not now_lrc[0]:
            return (False,f"显示歌词:获取歌词时出错.\n    -->位于索引{self.idx}\n{now_lrc[1]}")
        if not next_lrc[0]:
            return (False,f"显示歌词:获取歌词时出错.\n    -->位于索引{self.idx+1}\n{next_lrc[1]}")
        screen.fill(BLACK)
        self.progress=(self.idx+1)/self.max
        self.rect_width=round(self.width*self.progress,0)
        self.music_rect_width=round(self.width*(music_progress[0]/music_progress[1]),0)
        pg.draw.rect(screen,GRAY,(0,10,self.rect_width,10))
        pg.draw.rect(screen,WHITE,(0,0,self.music_rect_width,10))
        if type(now_lrc[1])==str:
            now_lrc=now_lrc[1]
        elif type(now_lrc[1])==lyric_line:
            now_lrc=now_lrc[1].lyric
        if type(next_lrc[1])==str:
            next_lrc=next_lrc[1]
        elif type(next_lrc[1])==lyric_line:
            next_lrc=next_lrc[1].lyric
        write_on_screen(screen,f"{self.idx+1} / {self.max}    {milliseconds_to_str(music_progress[0])} / {milliseconds_to_str(music_progress[1])} ({music_progress[0]} / {music_progress[1]}) {music_progress[0]/music_progress[1]*100:.2f}%    [{milliseconds_to_str((self.tick-DELAY) if self.tick-DELAY>=0 else 0)}] ({(self.tick-DELAY) if self.tick-DELAY>=0 else 0}) DELAY:{DELAY}"+("    (PAUSED)" if paused else ""),(50,30),GRAY,18)
        write_on_screen(screen,now_lrc,(100,int(self.height/3)),WHITE,48)
        write_on_screen(screen,next_lrc,(100,int(self.height/3*2)),GRAY,24)
        return (True,None)
    
    def next(self,tick:int,new=False):
        if not self.inited:
            return (False,"[内部错误] 下一句歌词:歌词尚未初始化.\n    -->位于索引-1")
        if self.idx+1>=self.max and not new:
            return (True,False)
        self.idx+=1
        if new:
            self.lyric.add_lyric(f"[{milliseconds_to_str(tick-DELAY)}]", self.idx)
            self.max+=1
        result=self.lyric.get_lyric(self.idx)[1].new_timestamp(f"{milliseconds_to_str(tick-DELAY)}")
        if not result[0]:
            return (False,f"下一句歌词:设置时间戳时出错.\n    -->位于索引{self.idx}\n{result[1]}")
        self.tick=tick
        return (True,True)
    
    def get_lyric(self):
        if not self.inited:
            return (False,"[内部错误] 获取管理器歌词:歌词尚未初始化.\n    -->位于索引-1")
        return (True,self.lyric)

class music_player:
    def __init__(self):
        self.inited = False
        self.data = None
        self.sr = None
        self.lengh = 0          # 毫秒
        self.current_frame = 0  # 样本索引
        self.start_time = None
        self._playing = False
        self.state = -1          # -1:未播放 0:暂停 1:播放

    def set_music(self, audio_file: str):
        if not os.path.exists(audio_file):
            return (False, f"设置音乐播放器音乐:音乐文件\"{audio_file}\"不存在.\n    -->位于索引-1")
        if not os.path.isfile(audio_file):
            return (False, f"设置音乐播放器音乐:音乐文件\"{audio_file}\"不是文件.\n    -->位于索引-1")
        self.audio_file = audio_file
        try:
            # 使用 librosa 加载，支持 mp3/ogg/wav 等
            data, sr = librosa.load(audio_file, sr=None, mono=False)
            if data.ndim == 1:
                data = data.reshape(-1, 1)
            else:
                data = data.T  # 转为 (样本数, 通道数)
            self.data = data.astype(np.float32)
            self.sr = sr
            total_sec = len(self.data) / sr
            self.lengh = int(round(total_sec * 1000, 0))
        except Exception:
            a = traceback.format_exc()
            print(a)
            return (False, f"设置音乐播放器音乐:音乐文件加载失败.推荐的音频格式包括mp3 ogg.\n    -->位于索引-1\n{a}")
        self.inited = True
        self.current_frame = 0
        self._playing = False
        self.state = -1
        return (True, self.lengh)

    def play(self):
        if not self.inited:
            return (False, "[内部错误] 播放音乐:音乐播放器尚未初始化.\n    -->位于索引-1")
        # 如果已经在播放，先停止并重置（模仿 pygame 的行为：从当前位置重新开始）
        if self._playing:
            sd.stop()
            # 不改变 current_frame，只是重新触发 start_time
        self._playing = True
        # 从 current_frame 播放到结尾
        sd.play(self.data[self.current_frame:], self.sr)
        self.start_time = time.perf_counter()
        self.state = 1
        return (True, self.get_pos()[1])

    def pause(self):
        if not self.inited:
            return (False, "[内部错误] 暂停音乐:音乐播放器尚未初始化.\n    -->位于索引-1")
        if self._playing:
            sd.stop()
            elapsed = time.perf_counter() - self.start_time
            self.current_frame += int(elapsed * self.sr)
            self._playing = False
            self.state = 0
        return (True, None)

    def unpause(self):
        if not self.inited:
            return (False, "[内部错误] 继续播放音乐:音乐播放器尚未初始化.\n    -->位于索引-1")
        if not self._playing and self.state == 0:
            self._playing = True
            sd.play(self.data[self.current_frame:], self.sr)
            self.start_time = time.perf_counter()
            self.state = 1
        return (True, None)

    def get_pos(self):
        if not self.inited:
            return (False, "[内部错误] 获取音乐进度:音乐播放器尚未初始化.\n    -->位于索引-1")
        total_frames = len(self.data)
        if not self._playing:
            pos_sec = self.current_frame / self.sr
        else:
            elapsed = time.perf_counter() - self.start_time
            pos_sec = self.current_frame / self.sr + elapsed
            # 如果已经播放到或超过总长度，视为结束
        if pos_sec * self.sr >= total_frames - 1e-6:
            return (True, -1)
        pos_ms = int(pos_sec * 1000)
        if pos_ms > self.lengh:
            pos_ms = self.lengh
        return (True, pos_ms)

    def set_pos(self, pos: int):
        if not self.inited:
            return (False, "[内部错误] 设置音乐进度:音乐播放器尚未初始化.\n    -->位于索引-1")
        if pos < 0 or pos > self.lengh:
            return (False, "[内部错误] 设置音乐进度:进度超出范围.\n    -->位于索引-1")
        target_sec = pos / 1000.0
        target_frame = int(target_sec * self.sr)
        # 如果正在播放，先停止当前流
        was_playing = self._playing
        if was_playing:
            sd.stop()
        self.current_frame = target_frame
        if was_playing:
            self._playing = True
            sd.play(self.data[self.current_frame:], self.sr)
            self.start_time = time.perf_counter()
            self.state = 1
        else:
            self.state = -1 if self.state == -1 else 0  # 保持原状态（未播放或暂停）
        return (True, None)

    def get_busy(self):
        if not self.inited:
            return (False, "[内部错误] 获取音乐状态:音乐播放器尚未初始化.\n    -->位于索引-1")
        # 注意：即使暂停，get_busy 也应返回 False（与 pygame.mixer.music.get_busy 一致）
        busy = self._playing and (not self.state == 0)
        return (True, busy)

    def stop(self):
        if not self.inited:
            return (False, "[内部错误] 停止音乐:音乐播放器尚未初始化.\n    -->位于索引-1")
        sd.stop()
        self._playing = False
        self.current_frame = 0
        self.state = -1
        return (True, None)

def font(size:int):
    return pg.font.Font("Minecraft AE.ttf",size)

def write_on_screen(screen:pg.Surface,text:str,pos:tuple,color:tuple,font_size:int):
    text=text.split("\n")
    margin=0
    for i,line in enumerate(text):
        rendered=font(font_size).render(line,True,color)
        if margin==0:
            margin=rendered.get_height()
        screen.blit(rendered,(pos[0],pos[1]+margin*i))

def error_screen(screen:pg.Surface,msg:str):
    screen.fill(BLACK)
    write_on_screen(screen,"Lyric Matcher遇到了错误...",(0,0),WHITE,48)
    write_on_screen(screen,msg,(0,55),GRAY,24)

def milliseconds_to_str(milliseconds:int):
    result=""
    minutes=str(milliseconds//60000)
    if len(minutes)<2:
        for i in range(2-len(minutes)):
            minutes="0"+minutes
    result+=minutes+":"
    seconds=str((milliseconds%60000)//1000)
    if len(seconds)<2:
        for i in range(2-len(seconds)):
            seconds="0"+seconds
    result+=seconds+"."
    milliseconds=milliseconds%1000
    if milliseconds<10:
        result+="00"+str(milliseconds)
    elif milliseconds<100:
        result+="0"+str(milliseconds)
    else:
        result+=str(milliseconds)
    return result

def lrc_timestamp_to_milliseconds(timestamp:str):
    if timestamp.startswith("["):
        timestamp=timestamp[1:]
    if timestamp.endswith("]"):
        timestamp=timestamp[:-1]
    timestamp=timestamp.replace(".",":").split(":")
    if len(timestamp)!=3:
        return (False,"[内部错误] 转换歌词时间戳:歌词时间戳格式错误.\n    -->位于索引-1")
    error=False
    for i in timestamp:
        if not i.isdigit():
            error=True
            break
    if error:
        return (False,"[内部错误] 转换歌词时间戳:歌词时间戳格式错误.\n    -->位于索引-1")
    converted=[]
    for i in timestamp:
        converted.append(int(i))
    return (True,converted[0]*60000+converted[1]*1000+converted[2])
import traceback

def main(audio_file:str,lyric_file:str=None):
    pg.init()

    error=False
    msg=""

    pg.display.set_caption("Lyric Matcher")
    screen=pg.display.set_mode((WIDTH,HEIGHT))
    clock=pg.time.Clock()
    screen.fill(BLACK)
    write_on_screen(screen,"Lyric Matcher 正在处理文件......",(100,int(HEIGHT/2-27)),WHITE,48)
    write_on_screen(screen,"(匹配模式)",(100,int(HEIGHT/2+27)),GRAY,24)
    pg.display.update()

    snd=music_player()
    result=snd.set_music(audio_file)
    if not result[0]:
        msg=f"Lyric Matcher:音乐文件\"{audio_file}\"加载失败.\n    -->位于索引-1\n{result[1]}"
        error=True

    lrc=lyric()
    if lyric_file is not None:
        result=lrc.load_from_file(lyric_file)
    else:
        lyric_file=".".join(audio_file.split(".")[:-1])+".lrc"
        result=lrc.load_from_file(lyric_file)
    if not result[0]:
        msg=f"Lyric Matcher:歌词文件\"{lyric_file}\"加载失败.\n    -->位于索引-1\n{result[1]}"
        error=True
    
    lrc_matcher=lyric_matcher()
    lrc_matcher.set_lyric(lrc)

    state=0     #0:初始界面  1:过歌词界面  2:保存界面
    setting_pos=False
    running=True

    while running:
        try:
            clock.tick(60)
            for event in pg.event.get():
                if event.type==pg.QUIT:
                    running=False
                elif error:
                    continue
                elif event.type==pg.KEYDOWN or event.type==pg.MOUSEBUTTONDOWN:
                    if state==0:
                        result=snd.play()
                        if not result[0]:
                            error=True
                            msg=f"[内部错误] Lyric Matcher:音乐文件\"{audio_file}\"播放失败.\n    -->位于索引-1\n{result[1]}"
                            break
                        state=1
                    elif state==1:
                        if event.key==pg.K_ESCAPE:
                            if snd.state==1:
                                result=snd.pause()
                                if not result[0]:
                                    error=True
                                    msg=f"[内部错误] Lyric Matcher:音乐文件\"{audio_file}\"暂停失败.\n    -->位于索引-1\n{result[1]}"
                                    break
                            elif snd.state==0:
                                result=snd.stop()
                                if not result[0]:
                                    error=True
                                    msg=f"[内部错误] Lyric Matcher:音乐文件\"{audio_file}\"停止失败.\n    -->位于索引-1\n{result[1]}"
                                    break
                                state=0
                                lrc_matcher.reset()
                        elif event.key==pg.K_TAB:
                            if snd.state==1:
                                result=lrc_matcher.next(snd.get_pos()[1],True)
                                if not result[0]:
                                    error=True
                                    msg=f"[内部错误] Lyric Matcher:添加歌词失败.\n    -->位于索引-1\n{result[1]}"
                                    break
                            elif snd.state==0:
                                snd.unpause()
                        elif event.key==pg.K_BACKSPACE:
                            if snd.state==1 and lrc_matcher.idx>=0:
                                timestamp=lrc_matcher.get_lyric()[1].get_lyric(lrc_matcher.idx-1)[1].timestamp
                                milliseconds=lrc_timestamp_to_milliseconds(timestamp)
                                if milliseconds[0]:
                                    result=snd.set_pos(milliseconds[1])
                                    if not result[0]:
                                        error=True
                                        msg=f"Lyric Matcher:设置音乐进度失败.\n    -->位于索引-1\n{result[1]}"
                                else:
                                    error=True
                                    msg=f"[内部错误] Lyric Matcher:转换歌词时间戳失败.\n    -->位于索引-1\n{milliseconds[1]}"
                                if not error:
                                    lrc_matcher.set_idx(lrc_matcher.idx-1)
                            else:
                                snd.unpause()
                        else:
                            if snd.state==1:
                                result=lrc_matcher.next(snd.get_pos()[1])
                                if not result[0]:
                                    error=True
                                    msg=f"[内部错误] Lyric Matcher:下一句歌词失败.\n    -->位于索引-1\n{result[1]}"
                                    break
                                if not result[1]:
                                    result=snd.stop()
                                    if not result[0]:
                                        error=True
                                        msg=f"[内部错误] Lyric Matcher:音乐文件\"{audio_file}\"停止失败.\n    -->位于索引-1\n{result[1]}"
                                        break
                                    state=2
                            elif snd.state==0:
                                snd.unpause()
                    elif state==2:
                        if event.key==pg.K_RETURN:
                            try:
                                with open(lyric_file,"w",encoding="utf-8") as f:
                                    l=lrc_matcher.get_lyric()
                                    if not l[0]:
                                        raise Exception(l[1])
                                    r=l[1].to_string()
                                    if not r[0]:
                                        raise Exception(r[1])
                                    f.write(r[1])
                            except Exception:
                                a=traceback.format_exc()
                                print(a)
                                msg=f"Lyric Matcher:保存歌词文件\"{lyric_file}\"失败.\n    -->位于索引-1\n{a}"
                                error=True
                            else:
                                running=False
                        elif event.key==pg.K_ESCAPE:
                            state=0
                            lrc_matcher.reset()
            if error:
                error_screen(screen,msg)
            elif state==0:
                screen.fill(BLACK)
                write_on_screen(screen,"按下任意按键开始...",(100,int(HEIGHT/2-27)),WHITE,48)
            elif state==1:
                lrc_matcher.show(screen,(snd.get_pos()[1],snd.lengh),paused=snd.state==0)
            elif state==2:
                screen.fill(BLACK)
                write_on_screen(screen,"按下回车键保存歌词,或按下Esc重新开始...",(100,int(HEIGHT/2-27)),WHITE,48)
        except Exception:
            error=True
            a=traceback.format_exc()
            print(a)
            msg=f"[内部错误] Lyric Matcher:出现未知错误.\n    -->位于索引-1\n{a}"
        finally:
            pg.display.update()

    pg.quit()
    sd.stop()

# ---------- 生成校准音频（单个周期 + 空拍，用于无限循环）----------
def generate_calibration_audio(beats_per_group=7, low_freq=440, high_freq=880,
                                beat_duration=0.0667, gap=0.2, sr=44100, attack=0.005):
    """
    生成一个周期的节拍音频（7拍 + 1个额外空拍）。
    返回:
        audio_data: (N,) mono float32
        high_offset_ms: int 高音在该周期内开始的毫秒偏移
        cycle_length_ms: int 整个周期（7拍+空拍）的长度（毫秒）
    """
    interval = beat_duration + gap                       # 一拍的总时长
    cycle_duration = interval * beats_per_group + interval   # 7拍 + 1空拍
    t = np.linspace(0, beat_duration, int(sr * beat_duration), endpoint=False)
    # 淡入淡出窗
    fade = np.ones_like(t)
    if attack > 0:
        fade_samples = int(sr * attack)
        fade[:fade_samples] = np.linspace(0, 1, fade_samples)
        fade[-fade_samples:] = np.linspace(1, 0, fade_samples)
    segments = []
    high_offset_sec = None
    for beat_idx in range(beats_per_group):
        freq = high_freq if beat_idx == beats_per_group - 1 else low_freq
        tone = np.sin(2 * np.pi * freq * t) * fade
        segments.append(tone)
        if beat_idx == beats_per_group - 1:
            high_offset_sec = beat_idx * interval     # 高音开始的绝对秒（周期内）
        # 添加普通间隔（不是最后一个拍子后）
        if beat_idx != beats_per_group - 1:
            silence_gap = np.zeros(int(sr * gap))
            segments.append(silence_gap)
    # 添加额外的一个完整空拍
    silence_extra = np.zeros(int(sr * interval))
    segments.append(silence_extra)
    audio = np.concatenate(segments).astype(np.float32)
    high_offset_ms = int(high_offset_sec * 1000) if high_offset_sec is not None else 0
    cycle_length_ms = int(cycle_duration * 1000)
    return audio, high_offset_ms, cycle_length_ms


def main_calibration():
    err = False
    msg = ""

    pg.init()

    screen = pg.display.set_mode((WIDTH, HEIGHT))
    pg.display.set_caption("延迟校准 - 按第7拍高音按任意键")
    clock = pg.time.Clock()
    font_large = font(int(HEIGHT / 12))
    font_small = font(int(HEIGHT / 20))
    screen.fill(BLACK)
    write_on_screen(screen,"Lyric Matcher 正在处理文件......",(100,int(HEIGHT/2-27)),WHITE,48)
    write_on_screen(screen,"(校准模式)",(100,int(HEIGHT/2+27)),GRAY,24)
    pg.display.update()

    # ---------- 生成音频 ----------
    beat_dur = 0.1 / 1.5       # 约0.0667
    gap_dur = 0.3 / 1.5        # 0.2
    audio_data, high_offset_ms, cycle_length_ms = generate_calibration_audio(
        beats_per_group=7,
        low_freq=440, high_freq=880,
        beat_duration=beat_dur, gap=gap_dur, sr=44100
    )
    # 保存临时文件
    temp_wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    sf.write(temp_wav.name, audio_data, 44100)
    temp_wav.close()

    player = music_player()
    player.set_music(temp_wav.name)

    # ---------- 交互数据 ----------
    deltas = []                # 有效差值（毫秒）
    current_progress = 0       # 有效次数
    last_recorded_cycle = -1   # 最近一次记录按键的周期序号（防止单周期内重复记录）

    # 节拍间隔（毫秒），用于高亮7个框
    interval_ms = (beat_dur + gap_dur) * 1000

    # 闪烁状态
    highlight_beat_idx = -1
    highlight_start_time = 0
    HIGHLIGHT_DURATION = 500   # ms

    player.play()
    running = True
    while running:
        try:
            current_time = player.get_pos()[1] - DELAY
            ok, pos_ms = player.get_pos()
            if not ok or pos_ms == -1:   # 播放结束 → 重新播放（无限循环）
                if len(deltas) < 10:
                    player.stop()
                    player.play()
                    continue
                else:
                    break

            # 计算周期内位置和当前周期序号
            if pos_ms >= 0:
                cycle_pos = pos_ms % cycle_length_ms
                # 确定当前亮哪个框（0～6）
                beat_idx_in_cycle = int(cycle_pos // interval_ms)
                if beat_idx_in_cycle < 7:
                    current_beat_index = beat_idx_in_cycle
                    if current_beat_index != highlight_beat_idx:
                        highlight_beat_idx = current_beat_index
                        highlight_start_time = current_time
                else:
                    highlight_beat_idx = -1
            else:
                highlight_beat_idx = -1

            if current_time - highlight_start_time > HIGHLIGHT_DURATION:
                highlight_beat_idx = -1

            # ---------- 事件处理 ----------
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    player.stop()
                    pg.quit()
                    sys.exit()
                if err:
                    # 假设 error_screen 已定义，这里保留原逻辑
                    error_screen(screen, msg)
                    continue
                if event.type == pg.KEYDOWN:
                    if event.key == pg.K_ESCAPE:
                        # 重置所有数据
                        deltas.clear()
                        current_progress = 0
                        last_recorded_cycle = -1
                        player.stop()
                        player.play()
                        highlight_beat_idx = -1
                        continue
                    # 非 Esc 键：尝试记录延迟
                    ok, pos_ms = player.get_pos()
                    if not ok or pos_ms < 0:
                        continue
                    cycle_pos = pos_ms % cycle_length_ms
                    current_cycle = pos_ms // cycle_length_ms
                    # 防止同一周期内重复记录
                    delta = cycle_pos - high_offset_ms
                    if abs(delta) <= cycle_length_ms:
                        deltas.append(delta)
                        current_progress = len(deltas)
                        last_recorded_cycle = current_cycle
                        if current_progress >= 10:
                            running = False
                            break

            # ---------- UI 绘制 ----------
            screen.fill(BLACK)

            # 绘制7个框
            box_size = min(WIDTH // 10, HEIGHT // 6)
            spacing = box_size // 2
            total_width = 7 * box_size + 6 * spacing
            start_x = (WIDTH - total_width) // 2
            y_pos = HEIGHT // 3
            for i in range(7):
                x = start_x + i * (box_size + spacing)
                rect = pg.Rect(x, y_pos, box_size, box_size)
                color = (200, 200, 50) if highlight_beat_idx == i else (80, 80, 100)
                pg.draw.rect(screen, color, rect)
                pg.draw.rect(screen, WHITE, rect, 3)
                num_surf = font_small.render(str(i + 1), True, GRAY)
                screen.blit(num_surf, (x + box_size // 2 - num_surf.get_width() // 2, y_pos - 30))

            # 显示进度和平均延迟
            avg_delay_ms = 0.0
            if deltas:
                avg_delay_ms = sum(deltas) / len(deltas)
            status_text = f"{current_progress}/10   {avg_delay_ms:.2f}ms"
            status_surf = font_large.render(status_text, True, (255, 255, 150) if DARK else (255, 0, 0))
            screen.blit(status_surf, (WIDTH // 2 - status_surf.get_width() // 2, y_pos + box_size + 60))

            pg.display.flip()
            clock.tick(60)

        except Exception:
            err = True
            a = traceback.format_exc()
            print(a)
            msg = f"[内部错误] Lyric Matcher:出现未知错误.\n    -->位于索引-1\n{a}"

    # ---------- 写入延迟 ----------
    if len(deltas) >= 10:
        avg_delay = sum(deltas) / len(deltas)
        delay_ms = int(round(avg_delay))
        script_path = sys.argv[0]
        try:
            with open(script_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            if lines and lines[0].startswith('DELAY='):
                lines[0] = f'DELAY={delay_ms}\n'
            else:
                lines.insert(0, f'DELAY={delay_ms}\n')
            with open(script_path, 'w', encoding='utf-8') as f:
                f.writelines(lines)
            print(f"校准完成！延迟 = {delay_ms} ms 已写入文件 {script_path}")
        except Exception as e:
            print(f"写入失败: {e}")
    else:
        print("未收集足够数据，未修改文件")

    os.unlink(temp_wav.name)
    pg.quit()
    sd.stop()

def command_line():
    print("\n======================================\n")
    print("Usage: python lyric_matcher.py   match    <audio_file> [lyric_file]")
    print("                                 calibrate  [delay:ms]")
    print("Enter options below:\n")
    print("What do you want the computer to do?(C for calibration, others for match)")
    u=input(">>>")
    if u=="C" or u=="c":
        print("Enter the delay (ms). Enter invalid type of int will open the calibration page.")
        u=input(">>>")
        try:
            delay=int(u)
            c=float(u)
            if delay!=c:
                raise ValueError
        except Exception:
            main_calibration()
        else:
            with open(sys.argv[0],'r',encoding="utf-8") as f:
                lines=f.readlines()
            lines[0]=f"DELAY={delay}"
            with open(sys.argv[0],'w',encoding="utf-8") as f:
                f.writelines(lines)
            print(f"校准完成! 延迟为{delay}")
    else:
        print("Enter audio file path:")
        audio_file=input(">>>")
        print(f"Enter lyric file path. If it is {".".join(audio_file.split(".")[:-1])+".lrc"}, input empty str.")
        lrc_file=input(">>>")
        if lrc_file=="":
            lrc_file=None
        main(audio_file,lrc_file)

if __name__=="__main__":
    options=sys.argv[1:]
    if len(options)==0:
        command_line()
    elif options[0] == "match" and len(options) in [2,3]:
        main(*options)
    elif options[0] == "calibrate" and len(options)==1:
        main_calibration()
    elif options[0] == "calibrate" and len(options)==2:
        u=options[1]
        try:
            delay=int(u)
            c=float(u)
            if delay!=c:
                raise ValueError
        except Exception:
            main_calibration()
        else:
            with open(sys.argv[0],'r',encoding="utf-8") as f:
                lines=f.readlines()
            lines[0]=f"DELAY={delay}"
            with open(sys.argv[0],'w',encoding="utf-8") as f:
                f.writelines(lines)
            print(f"校准完成! 延迟为{delay}")
    elif sys.argv[0].endswith(".py"):
        command_line()
    sys.exit(0)