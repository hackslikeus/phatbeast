# phatbeast
A Pi Playlist Player written in python using MPD, MPC, Cava, Nginx, Flask and Tornado. <br> 
**Instructions:**  Install Dietpi Os and the following software: <br> 
<image width="536" height="267" alt="i hate github" src="https://github.com/user-attachments/assets/8ecf61ee-ca2b-49a8-8ffa-ae65dbb4d93b"/> <br>
Squeezelite, Dietpi Dashboard, RPI Monitor and Wiring Pi may be overkill, but at least use Nginx, MPD (don't forget to install MPC afterwards from command line), <br>
```apt install mpc  
```<br>
CAVA, Alsa, and the Python libraries. <br>
<img width="563" height="346" alt="Screenshot 2026-12-10card1" src="https://github.com/user-attachments/assets/d5198699-8052-48f8-aa91-9f98b3debfd2"/> <br>
Visit the configs folder for suggestions on how to configure /etc/asound.conf, cava and /etc/mpd.conf. <br>
<img width="523" height="340" alt="Screenshot 2026-12-10card2" src="https://github.com/user-attachments/assets/a1e57a59-b889-44d5-a708-0c9d14ca2ff8"/>
<br>
<img width="581" height="367" alt="Screenshot 2026-12-10card3" src="https://github.com/user-attachments/assets/7d50e4de-8550-4a20-9d51-7aca20488c6f"/> <br> 
Tested on both Dietpi and Raspberry pi OS. Will work on both platforms, but if you are using additional clients, such as squeezelite or another MPD client, use Dietpi as you will find resource conflicts and slower boot times with Raspberry Pi OS.  If you have a large music collection, use a database backend such as SQL lite, or Maria DB.<br>
No need to git clone, just copy the .py file to a local folder and run from there. <br>  On dietpi-software - Cava install, you will be asked how to handle startup - choose **Cancel**: the python script will initiate. <br>
For the reboot and shutdown commands to function:  A rule is needed for the reboot and shutdown commands to do their thing: <br>
```bash 
echo 'pi ALL=(ALL) NOPASSWD: /sbin/shutdown, /sbin/reboot' | sudo tee /etc/sudoers.d/pi-shutdown
sudo chmod 440 /etc/sudoers.d/pi-shutdown 
   
