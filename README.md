# **PURPOSE**
### this python project is a game made to train your brain by making you calculate big numbers very fast on operations of:

* addition
* subtraction
* multiplication
* division
* square
* root
* remainder
* discriminant (quadratic function)
  
# **REQUIREMENTS**
### this project only uses one outside library which is:

* PySide6 ( for clean UI rendering )

# **CONCEPT**
### you get a fixed amount of time ( e.g. 120s ) to complete various selected mathematical operations selected by you beforehand and then for each correct answer you get a point

 you can rush against others to be the highest on the leaderboard made ( it's in sqlite3 for now it works locally only) and it only works on preset difficulties and times to prevent unfair results from getting in

# **RUN**

*to run the application you need PySide6 package in your .venv/ or globally*
### the script below creates the .venv/ if it's missing and downloads PySide6 to prevent unnecessary hassle from the user

```python
python -m quickmath
```

# **CREDITS**
### game is **heavily inspired** with https://arithmetic.zetamac.com/ 