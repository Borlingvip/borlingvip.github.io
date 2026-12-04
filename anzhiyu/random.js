var posts=["/posts/17216/","/posts/18111/","/posts/49266/","/posts/20251231/","/posts/30514/","/posts/46874/","/posts/39133/","/posts/d50a/","/posts/11491/","/posts/22541/","/posts/57322/","/posts/55029/","/posts/2997/","/posts/10959/","/posts/35501/","/posts/23223/","/posts/14616/","/posts/11992/","/posts/9823/","/posts/50965/","/posts/30098/","/posts/28013/","/posts/55347/","/posts/6000/","/posts/61592/","/posts/42669/","/posts/41416/","/posts/62800/","/posts/39293/","/posts/6890/","/posts/37410/","/posts/56549/"];// posts 里的路径已经带前导斜杠，再拼 '/' 会得到 "//posts/xxx/"。
// 协议相对 URL 会被当成另一个主机，pjax 静默失败，所以这里直接传。
function toRandomPost() {
  pjax.loadUrl(posts[Math.floor(Math.random() * posts.length)]);
}
