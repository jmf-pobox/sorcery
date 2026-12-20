def passed($name): any(.steps[]; .name == $name and .conclusion == "success");
.headSha == $head and .conclusion == "success" and
any(.jobs[]; .name == "test" and
    passed("Measure Python and C++ coverage against the merge base") and
    passed("Check the SonarQube Cloud quality gate"))
